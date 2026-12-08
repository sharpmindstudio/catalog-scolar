import os
from datetime import date, time
from dotenv import load_dotenv
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from catalog.models import Absenta, AnScolar, Elev, Materie, Modul, Nota, Orar, SetariSecuritate
from catalog.services.adservio import AdservioClient

DAY_MAP = {"Mon": 1, "Tue": 2, "Wed": 3, "Thu": 4, "Fri": 5, "Sat": 6, "Sun": 7}
WEEK_MAP = {"all": "toate", "odd": "impara", "even": "para"}
TIP_NOTA_MAP = {
    "NT_ORAL": "oral",
    "NT_TEST": "test",
    "NT_LUCRARE": "test",
    "NT_PROIECT": "proiect",
    "NT_PORTOFOLIU": "proiect",
    "NT_TEMA": "tema",
    "NT_ACTIVITATE": "tema",
    "NT_EVALUARE": "evaluare",
    "NT_TEZA": "evaluare",
}


def make_prescurtare(raw_presc: str, nume: str) -> str:
    raw = (raw_presc or "").strip()
    if raw and len(raw) <= 12:
        return raw
    words = [w for w in nume.replace("-", " ").split() if len(w) > 2]
    if len(words) >= 2:
        return "".join(w[0].upper() for w in words)[:6]
    return nume[:4].upper()


def map_calificativ(val) -> str:
    try:
        v = float(val)
    except (TypeError, ValueError):
        s = str(val or "").strip().upper()
        return s if s in ("FB", "B", "S", "I") else "B"
    if v >= 9:
        return "FB"
    if v >= 7:
        return "B"
    if v >= 5:
        return "S"
    return "I"


def clean_color(raw: str | None) -> str:
    c = (raw or "").strip()
    if len(c) == 7 and c.startswith("#"):
        return c
    return "#6366f1"


def format_teacher(cadru: dict | None) -> str:
    if not cadru:
        return ""
    first = (cadru.get("uaFirstName") or "").strip()
    last = (cadru.get("uaLastName") or "").strip()
    return f"{first} {last}".strip()


class Command(BaseCommand):
    help = "Sincronizează materii, calificative/note, absențe și orar din Adservio"

    def add_arguments(self, parser):
        parser.add_argument("--elev-adservio-id", type=int, default=None)
        parser.add_argument("--clasa-adservio-id", type=int, default=None)
        parser.add_argument("--asc-id", type=int, default=None)
        parser.add_argument("--elev-local-id", type=int, default=None)
        parser.add_argument("--date", type=str, default=None)
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--headed", action="store_true")
        parser.add_argument("--sync-modules", action="store_true")

    def _record_status(self, status_text: str):
        try:
            sec = SetariSecuritate.get_solo()
            sec.adservio_ultima_sincronizare = timezone.now()
            sec.adservio_ultimul_status = status_text[:250]
            sec.save(update_fields=["adservio_ultima_sincronizare", "adservio_ultimul_status"])
        except Exception:
            pass

    def handle(self, *args, **options):
        load_dotenv()
        user = os.environ.get("ADSERVIO_USER", "")
        pwd = os.environ.get("ADSERVIO_PASS", "")
        elev_ads_id = options["elev_adservio_id"] or int(os.environ.get("ADSERVIO_ELEV_ID", "3416265"))
        clasa_ads_id = options["clasa_adservio_id"] or int(os.environ.get("ADSERVIO_CLASA_ID", "533"))
        asc_id = options["asc_id"] or int(os.environ.get("ADSERVIO_ASC_ID", "32"))
        ref_date = date.fromisoformat(options["date"]) if options["date"] else None
        dry_run = options["dry_run"]

        if options["elev_local_id"]:
            elev = Elev.objects.filter(pk=options["elev_local_id"]).first()
        else:
            elev = Elev.objects.filter(este_implicit=True).first() or Elev.objects.first()
        an_activ = AnScolar.objects.filter(este_activ=True).first() or AnScolar.objects.first()

        if not elev or not an_activ:
            msg = "Trebuie să existe cel puțin un Elev și un AnScolar activ în baza de date!"
            if not dry_run:
                self._record_status(f"Eroare: {msg}")
            raise CommandError(msg)

        try:
            client = AdservioClient(username=user, password=pwd, headless=not options["headed"])
            payload = client.fetch_catalog_data(
                elev_id=elev_ads_id,
                clasa_id=clasa_ads_id,
                asc_id=asc_id,
                ref_date=ref_date,
                include_periods=options["sync_modules"],
            )

            repartizare = payload["repartizare"]
            timetable_weeks = payload["timetable_weeks"]

            activities_by_id = {}
            for week_data in timetable_weeks:
                if not isinstance(week_data, dict):
                    continue
                for _day_str, day_obj in week_data.items():
                    for act in (day_obj or {}).get("activities", []):
                        act_id = str(act.get("id", ""))
                        if act_id and act_id not in activities_by_id:
                            activities_by_id[act_id] = act

            if dry_run:
                total_note = sum(len(m.get("note") or []) for m in repartizare)
                total_abs = sum(len(m.get("absente") or []) for m in repartizare)
                self.stdout.write(
                    f"DRY RUN: {len(repartizare)} materii, {total_note} note, "
                    f"{total_abs} absențe, {len(activities_by_id)} ore."
                )
                return

            stats = {
                "materii_new": 0, "materii_upd": 0,
                "note_new": 0, "note_upd": 0,
                "abs_new": 0, "abs_upd": 0,
                "orar_new": 0, "orar_upd": 0, "orar_del": 0,
            }
            materii_by_mat_id = {}

            with transaction.atomic():
                for item in repartizare:
                    mat_data = item.get("cmcMaterie") or {}
                    mat_id = str(mat_data.get("matID") or "").strip()
                    mat_nume = (mat_data.get("matNume") or "").strip()
                    if not mat_id or not mat_nume:
                        continue

                    note_list = item.get("note") or []
                    is_calificativ = str(item.get("cmcGradeSystemID")) == "2" or any(
                        ((n.get("type") or {}).get("scale") == "calificative") for n in note_list
                    )
                    sistem = "calificativ" if is_calificativ else "numeric"
                    profesor = format_teacher(item.get("cmcCadru"))
                    culoare = clean_color(mat_data.get("matColor"))
                    prescurtare = make_prescurtare(mat_data.get("matPrescurtare"), mat_nume)

                    materie = Materie.objects.filter(
                        elev=elev, an_scolar=an_activ, adservio_id=mat_id
                    ).first() or Materie.objects.filter(
                        elev=elev, an_scolar=an_activ, nume__iexact=mat_nume
                    ).first()

                    if materie:
                        materie.adservio_id = mat_id
                        materie.nume = mat_nume
                        if profesor:
                            materie.profesor = profesor
                        materie.sistem_notare = sistem
                        if not materie.culoare or materie.culoare == "#6366f1":
                            materie.culoare = culoare
                        if not materie.prescurtare:
                            materie.prescurtare = prescurtare
                        materie.save()
                        stats["materii_upd"] += 1
                    else:
                        materie = Materie.objects.create(
                            elev=elev,
                            an_scolar=an_activ,
                            adservio_id=mat_id,
                            nume=mat_nume,
                            prescurtare=prescurtare,
                            profesor=profesor,
                            sistem_notare=sistem,
                            culoare=culoare,
                        )
                        stats["materii_new"] += 1

                    materii_by_mat_id[mat_id] = materie

                    for n in note_list:
                        nota_id = str(n.get("notaID") or "").strip()
                        nota_data_str = n.get("notaData")
                        if not nota_id or not nota_data_str:
                            continue

                        n_type = n.get("type") or {}
                        n_is_calif = (n_type.get("scale") == "calificative") or (sistem == "calificativ")
                        val_raw = n.get("notaValoare")
                        val_num = None
                        calif = ""
                        if n_is_calif:
                            calif = map_calificativ(val_raw)
                        elif val_raw is not None:
                            val_num = int(round(float(val_raw)))

                        tip = TIP_NOTA_MAP.get(n_type.get("name") or "", "oral")
                        obs = (n.get("notaObs") or "").strip()[:255]

                        _, created = Nota.objects.update_or_create(
                            adservio_id=nota_id,
                            defaults={
                                "elev": elev,
                                "materie": materie,
                                "data": date.fromisoformat(nota_data_str),
                                "valoare_numerica": val_num,
                                "calificativ": calif,
                                "tip": tip,
                                "observatii": obs,
                            },
                        )
                        stats["note_new" if created else "note_upd"] += 1

                    for a in item.get("absente") or []:
                        abs_id = str(a.get("absID") or "").strip()
                        abs_data_str = a.get("absData")
                        if not abs_id or not abs_data_str:
                            continue

                        este_motivata = str(a.get("absStatus")) == "2" or bool(a.get("absMotivareData"))
                        status = "motivata" if este_motivata else "nemotivata"
                        motiv = (a.get("absObs") or "").strip()[:255]

                        _, created = Absenta.objects.update_or_create(
                            adservio_id=abs_id,
                            defaults={
                                "elev": elev,
                                "materie": materie,
                                "data": date.fromisoformat(abs_data_str),
                                "status": status,
                                "motiv": motiv,
                            },
                        )
                        stats["abs_new" if created else "abs_upd"] += 1

                if activities_by_id:
                    synced_orar_ids = set()
                    for act_id, act in activities_by_id.items():
                        zi = DAY_MAP.get(act.get("dayID"))
                        slot = act.get("slot") or {}
                        subj = act.get("subject") or {}
                        mat_id = str(subj.get("matID") or "").strip()
                        if not zi or not slot.get("startHour") or not slot.get("endHour") or not mat_id:
                            continue

                        materie = materii_by_mat_id.get(mat_id)
                        if not materie:
                            mat_nume = (subj.get("matNume") or "Activitate").strip()
                            materie, _ = Materie.objects.get_or_create(
                                elev=elev,
                                an_scolar=an_activ,
                                nume=mat_nume,
                                defaults={
                                    "adservio_id": mat_id,
                                    "prescurtare": make_prescurtare("", mat_nume),
                                    "profesor": format_teacher(act.get("teacher")),
                                    "culoare": clean_color(subj.get("matColor")),
                                },
                            )
                            materii_by_mat_id[mat_id] = materie

                        sala = ((act.get("room") or {}).get("name") or "").strip()[:50]
                        sapt_tip = WEEK_MAP.get(act.get("weekType") or "all", "toate")

                        _, created = Orar.objects.update_or_create(
                            adservio_id=act_id,
                            defaults={
                                "elev": elev,
                                "an_scolar": an_activ,
                                "zi_saptamana": zi,
                                "ora_start": time.fromisoformat(slot["startHour"]),
                                "ora_sfarsit": time.fromisoformat(slot["endHour"]),
                                "materie": materie,
                                "sala": sala,
                                "saptamana_tip": sapt_tip,
                            },
                        )
                        synced_orar_ids.add(act_id)
                        stats["orar_new" if created else "orar_upd"] += 1

                    deleted_cnt, _ = (
                        Orar.objects.filter(elev=elev, an_scolar=an_activ, adservio_id__isnull=False)
                        .exclude(adservio_id__in=synced_orar_ids)
                        .delete()
                    )
                    stats["orar_del"] = deleted_cnt

                if options["sync_modules"]:
                    for p_item in payload.get("periods") or []:
                        if p_item.get("sanType") != "modul":
                            continue
                        nr = int(p_item["sanPozitiaAfisare"])
                        Modul.objects.update_or_create(
                            an_scolar=an_activ,
                            numar=nr,
                            defaults={
                                "nume": f"Modulul {nr}",
                                "data_start": date.fromisoformat(p_item["sanDataStart"]),
                                "data_sfarsit": date.fromisoformat(p_item["sanDataEnd"]),
                            },
                        )

            summary_short = (
                f"OK: +{stats['note_new']} note noi ({stats['note_upd']} act.), "
                f"+{stats['abs_new']} absențe noi ({stats['abs_upd']} act.), "
                f"{stats['orar_new'] + stats['orar_upd']} ore orar."
            )
            self._record_status(summary_short)
            self.stdout.write(self.style.SUCCESS(f"Sincronizare completă ({elev.prenume}): {summary_short}"))
        except Exception as exc:
            if not dry_run:
                self._record_status(f"Eroare: {exc}")
            raise CommandError(str(exc)) from exc
