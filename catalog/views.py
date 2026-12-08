import calendar
import re
import time
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Q
import json
from django.core.management import call_command
from .services.adservio import get_default_state_file

from .templatetags.catalog_extras import formateaza_data_ro
from .models import (
    Elev, AnScolar, Modul, EvenimentCalendar,
    Materie, Orar, Nota, Absenta, SetariSecuritate
)
from .forms import (
    ElevForm, NotaForm, AbsentaForm, MaterieForm,
    OrarForm, EvenimentCalendarForm, ModulForm, AnScolarForm
)


def _get_context_base(request):
    elev_id = request.session.get('elev_selectat_id')
    elev = Elev.objects.filter(id=elev_id).first() if elev_id else None
    if not elev:
        elev = Elev.objects.filter(este_implicit=True).first() or Elev.objects.first()
    an = AnScolar.objects.filter(este_activ=True).first() or AnScolar.objects.first()
    return elev, an


def _get_zile_studiu():
    try:
        return SetariSecuritate.get_solo().zile_studiu or 5
    except Exception:
        return 5


def _tip_saptamana_data(an, target_date):
    ref = an.data_start if (an and an.data_start) else date(target_date.year, 9, 1)
    luni_ref = ref - timedelta(days=ref.weekday())
    luni_target = target_date - timedelta(days=target_date.weekday())
    diff_sapt = max(0, (luni_target - luni_ref).days // 7)
    nr_sapt = diff_sapt + 1
    return ('impara' if nr_sapt % 2 == 1 else 'para'), nr_sapt


def _ore_pentru_data(elev, an, target_date):
    max_zi = _get_zile_studiu()
    zi_sapt = target_date.isoweekday()
    if zi_sapt > max_zi:
        return []
    tip_sapt, _ = _tip_saptamana_data(an, target_date)
    return list(
        Orar.objects.filter(
            elev=elev,
            an_scolar=an,
            zi_saptamana=zi_sapt,
            saptamana_tip__in=('toate', tip_sapt)
        ).select_related('materie')
    )


def _urmatorul_program_scolar(elev, an, azi):
    max_zi = _get_zile_studiu()
    zile_nume = ['', 'Luni', 'Marți', 'Miercuri', 'Joi', 'Vineri', 'Sâmbătă', 'Duminică']
    evenimente_libere = list(
        EvenimentCalendar.objects.filter(
            an_scolar=an,
            data_sfarsit__gte=azi + timedelta(days=1),
            tip__in=('vacanta', 'sarbatoare')
        ).filter(Q(elev__isnull=True) | Q(elev=elev))
    )

    for offset in range(1, 45):
        cand = azi + timedelta(days=offset)
        zi_sapt = cand.isoweekday()
        if zi_sapt > max_zi:
            continue
        este_vacanta = any(e.data_start <= cand <= (e.data_sfarsit or e.data_start) for e in evenimente_libere)
        if este_vacanta:
            continue
        ore = _ore_pentru_data(elev, an, cand)
        tip_sapt, nr_sapt = _tip_saptamana_data(an, cand)
        return {
            'data': cand,
            'zi_nume': zile_nume[zi_sapt],
            'tip_sapt': 'Săpt. Impară' if tip_sapt == 'impara' else 'Săpt. Pară',
            'nr_sapt': nr_sapt,
            'ore': ore,
        }
    return None


def verifica_pin(request):
    sec = SetariSecuritate.get_solo()
    next_url = request.GET.get('next') or request.POST.get('next') or '/setari/'
    if not next_url.startswith('/'):
        next_url = '/setari/'

    if not sec.pin_activ:
        return redirect(next_url)

    eroare = None
    if request.method == 'POST':
        cod = (request.POST.get('pin_cod') or '').strip()
        if cod == sec.pin_cod:
            request.session['pin_autentificat_la'] = time.time()
            messages.success(request, "Acces deblocat pentru 30 de minute.")
            return redirect(next_url)
        else:
            eroare = "Cod PIN incorect. Încearcă din nou."

    return render(request, 'catalog/pin.html', {'next_url': next_url, 'eroare': eroare})


def blocheaza_pin(request):
    request.session.pop('pin_autentificat_la', None)
    messages.info(request, "Sesiunea a fost blocată.")
    return redirect('dashboard')


def salveaza_pin(request):
    if request.method == 'POST':
        sec = SetariSecuritate.get_solo()
        activ = request.POST.get('pin_activ') == 'on'
        cod_nou = (request.POST.get('pin_cod') or '').strip()

        if cod_nou:
            if not re.match(r'^[A-Za-z0-9]{4,16}$', cod_nou):
                messages.error(request, "PIN-ul trebuie să conțină între 4 și 16 cifre sau litere (fără spații/simboluri).")
                return redirect('setari')
            sec.pin_cod = cod_nou

        fmt_nou = (request.POST.get('format_data') or '').strip()
        if fmt_nou in ('d.m.Y', 'd/m/Y', 'Y-m-d', 'd M Y'):
            sec.format_data = fmt_nou

        zile_nou = request.POST.get('zile_studiu')
        if zile_nou in ('5', '7'):
            sec.zile_studiu = int(zile_nou)

        sec.pin_activ = activ
        sec.save()
        if activ:
            request.session['pin_autentificat_la'] = time.time()
            messages.success(request, "Setările generale și de securitate au fost salvate.")
        else:
            request.session.pop('pin_autentificat_la', None)
            messages.info(request, "Setările au fost salvate (protecția PIN este dezactivată).")
    return redirect('setari')


def schimba_elev(request, elev_id):
    elev = get_object_or_404(Elev, id=elev_id)
    request.session['elev_selectat_id'] = elev.id
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


def dashboard(request):
    elev, an = _get_context_base(request)
    if not elev or not an:
        return redirect('setari')

    azi = timezone.localdate()
    try:
        luna = int(request.GET.get('luna', azi.month))
        anul = int(request.GET.get('an', azi.year))
        if not (1 <= luna <= 12):
            luna = azi.month
    except ValueError:
        luna, anul = azi.month, azi.year

    primul_zi_luna = date(anul, luna, 1)
    luna_ant = (primul_zi_luna - timedelta(days=1)).replace(day=1)
    ultima_zi_num = calendar.monthrange(anul, luna)[1]
    ultima_zi_luna = date(anul, luna, ultima_zi_num)
    luna_urm = (ultima_zi_luna + timedelta(days=1)).replace(day=1)

    note_luna = Nota.objects.filter(
        elev=elev, materie__an_scolar=an,
        data__range=(primul_zi_luna, ultima_zi_luna)
    ).select_related('materie')

    absente_luna = Absenta.objects.filter(
        elev=elev, materie__an_scolar=an,
        data__range=(primul_zi_luna, ultima_zi_luna)
    ).select_related('materie')

    evenimente_luna = EvenimentCalendar.objects.filter(
        an_scolar=an,
        data_start__lte=ultima_zi_luna,
        data_sfarsit__gte=primul_zi_luna
    ).filter(Q(elev__isnull=True) | Q(elev=elev))

    cal = calendar.Calendar(firstweekday=0)
    saptamani_calendar = []
    for sapt in cal.monthdatescalendar(anul, luna):
        rand = []
        for d in sapt:
            in_luna = (d.month == luna)
            note_zi = [n for n in note_luna if n.data == d]
            abs_zi = [a for a in absente_luna if a.data == d]
            ev_zi = [e for e in evenimente_luna if e.data_start <= d <= (e.data_sfarsit or e.data_start)]
            este_liber = any(e.blocheaza_orele for e in ev_zi)
            rand.append({
                'data': d,
                'in_luna': in_luna,
                'este_azi': (d == azi),
                'note': note_zi,
                'absente': abs_zi,
                'evenimente': ev_zi,
                'este_liber': este_liber,
            })
        saptamani_calendar.append(rand)

    materii = Materie.objects.filter(elev=elev, an_scolar=an, activa=True).prefetch_related('note')
    situatie_materii = []
    suma_medii = Decimal('0.00')
    nr_medii_numerice = 0

    for mat in materii:
        medie = mat.calculeaza_medie()
        procent = 0
        if isinstance(medie, Decimal):
            procent = int(medie * 10)
            if an.rotunjire_medie:
                medie_rot = medie.quantize(Decimal('1'), rounding=ROUND_HALF_UP)
                suma_medii += medie_rot
            else:
                suma_medii += medie
            nr_medii_numerice += 1
        elif medie in ('FB', 'B', 'S', 'I'):
            procent = {'FB': 100, 'B': 75, 'S': 50, 'I': 25}[medie]

        situatie_materii.append({
            'materie': mat,
            'medie': medie,
            'nr_note': mat.note.count(),
            'procent': procent,
        })

    media_generala = None
    if nr_medii_numerice > 0:
        media_generala = (suma_medii / Decimal(nr_medii_numerice)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    toate_notele = Nota.objects.filter(elev=elev, materie__an_scolar=an).select_related('materie')
    toate_absentele = Absenta.objects.filter(elev=elev, materie__an_scolar=an)
    abs_nemotivate = toate_absentele.filter(status='nemotivata').count()
    abs_motivate = toate_absentele.filter(status='motivata').count()

    modul_curent = Modul.objects.filter(an_scolar=an, data_start__lte=azi, data_sfarsit__gte=azi).first()
    zile_ramase_modul = (modul_curent.data_sfarsit - azi).days if modul_curent else None

    note_grafic = list(
        toate_notele.filter(valoare_numerica__isnull=False).order_by('data', 'creat_la')[:15]
    )
    grafic_labels = [f"{n.data.strftime('%d.%m')} ({n.materie.prescurtare})" for n in note_grafic]
    grafic_values = [n.valoare_numerica for n in note_grafic]

    orar_azi = _ore_pentru_data(elev, an, azi)
    tip_sapt_azi, nr_sapt_azi = _tip_saptamana_data(an, azi)
    orar_urmator = _urmatorul_program_scolar(elev, an, azi)

    luni_ro = [
        '', 'Ianuarie', 'Februarie', 'Martie', 'Aprilie', 'Mai', 'Iunie',
        'Iulie', 'August', 'Septembrie', 'Octombrie', 'Noiembrie', 'Decembrie'
    ]

    context = {
        'luna_nume': luni_ro[luna],
        'luna_num': luna,
        'anul_num': anul,
        'luna_ant': luna_ant,
        'luna_urm': luna_urm,
        'saptamani_calendar': saptamani_calendar,
        'situatie_materii': situatie_materii,
        'media_generala': media_generala,
        'total_note': toate_notele.count(),
        'abs_nemotivate': abs_nemotivate,
        'abs_motivate': abs_motivate,
        'modul_curent': modul_curent,
        'zile_ramase_modul': zile_ramase_modul,
        'grafic_labels': grafic_labels,
        'grafic_values': grafic_values,
        'orar_azi': orar_azi,
        'tip_sapt_azi': 'Săpt. Impară' if tip_sapt_azi == 'impara' else 'Săpt. Pară',
        'nr_sapt_azi': nr_sapt_azi,
        'orar_urmator': orar_urmator,
        'nota_form': NotaForm(elev=elev, an_scolar=an, initial={'data': azi}),
        'absenta_form': AbsentaForm(elev=elev, an_scolar=an, initial={'data': azi}),
    }
    return render(request, 'catalog/dashboard.html', context)


def detalii_zi_api(request, data_str):
    elev, an = _get_context_base(request)
    try:
        d = datetime.strptime(data_str, '%Y-%m-%d').date()
    except ValueError:
        return JsonResponse({'error': 'Dată invalidă'}, status=400)

    note = Nota.objects.filter(elev=elev, data=d).select_related('materie')
    absente = Absenta.objects.filter(elev=elev, data=d).select_related('materie')
    evenimente = EvenimentCalendar.objects.filter(
        an_scolar=an, data_start__lte=d, data_sfarsit__gte=d
    ).filter(Q(elev__isnull=True) | Q(elev=elev))

    ore = _ore_pentru_data(elev, an, d)
    tip_sapt, nr_sapt = _tip_saptamana_data(an, d)

    return JsonResponse({
        'data_afisare': f"{formateaza_data_ro(d)} (S{nr_sapt} • {'Impară' if tip_sapt == 'impara' else 'Pară'})",
        'data_iso': d.isoformat(),
        'note': [
            {
                'id': n.id,
                'materie': n.materie.nume,
                'culoare': n.materie.culoare,
                'valoare': n.afisare,
                'tip': n.get_tip_display(),
                'observatii': n.observatii,
            } for n in note
        ],
        'absente': [
            {
                'id': a.id,
                'materie': a.materie.nume,
                'status': a.get_status_display(),
                'este_motivata': a.status == 'motivata',
                'motiv': a.motiv,
            } for a in absente
        ],
        'evenimente': [
            {
                'titlu': e.titlu,
                'tip': e.get_tip_display(),
                'blocheaza': e.blocheaza_orele,
            } for e in evenimente
        ],
        'orar': [
            {
                'interval': f"{o.ora_start.strftime('%H:%M')} - {o.ora_sfarsit.strftime('%H:%M')}",
                'materie': o.materie.nume,
                'sala': o.sala,
            } for o in ore
        ]
    })


def lista_note(request):
    elev, an = _get_context_base(request)
    if not elev or not an:
        return redirect('setari')

    if request.method == 'POST':
        form = NotaForm(request.POST, elev=elev, an_scolar=an)
        if form.is_valid():
            nota = form.save(commit=False)
            nota.elev = elev
            ev_liber = EvenimentCalendar.objects.filter(
                an_scolar=an, data_start__lte=nota.data, data_sfarsit__gte=nota.data,
                tip__in=('vacanta', 'sarbatoare')
            ).first()
            nota.save()
            if ev_liber:
                messages.warning(request, f"Notă adăugată, atenție: data aleasă este în perioada „{ev_liber.titlu}”.")
            else:
                messages.success(request, f"Notă salvată la {nota.materie.nume}!")
            return redirect(request.POST.get('next') or 'lista_note')
    else:
        form = NotaForm(elev=elev, an_scolar=an, initial={'data': timezone.localdate()})

    materie_filtru = request.GET.get('materie')
    note = Nota.objects.filter(elev=elev, materie__an_scolar=an).select_related('materie')
    if materie_filtru:
        note = note.filter(materie_id=materie_filtru)

    materii = Materie.objects.filter(elev=elev, an_scolar=an, activa=True)
    return render(request, 'catalog/note.html', {
        'note': note,
        'materii': materii,
        'materie_filtru': int(materie_filtru) if materie_filtru and materie_filtru.isdigit() else None,
        'form': form,
    })


def editeaza_nota(request, nota_id):
    elev, an = _get_context_base(request)
    nota = get_object_or_404(Nota, id=nota_id)
    if request.method == 'POST':
        form = NotaForm(request.POST, instance=nota, elev=elev, an_scolar=an)
        if form.is_valid():
            form.save()
            messages.success(request, "Nota a fost actualizată!")
    return redirect('lista_note')


def sterge_nota(request, nota_id):
    nota = get_object_or_404(Nota, id=nota_id)
    nota.delete()
    messages.info(request, "Nota a fost ștearsă.")
    return redirect(request.META.get('HTTP_REFERER', 'lista_note'))


def lista_absente(request):
    elev, an = _get_context_base(request)
    if not elev or not an:
        return redirect('setari')

    if request.method == 'POST':
        form = AbsentaForm(request.POST, request.FILES, elev=elev, an_scolar=an)
        if form.is_valid():
            absenta = form.save(commit=False)
            absenta.elev = elev
            absenta.save()
            messages.success(request, f"Absență înregistrată la {absenta.materie.nume}.")
            return redirect(request.POST.get('next') or 'lista_absente')
    else:
        form = AbsentaForm(elev=elev, an_scolar=an, initial={'data': timezone.localdate()})

    absente = Absenta.objects.filter(elev=elev, materie__an_scolar=an).select_related('materie')
    nemotivate = absente.filter(status='nemotivata').count()
    motivate = absente.filter(status='motivata').count()

    return render(request, 'catalog/absente.html', {
        'absente': absente,
        'nemotivate': nemotivate,
        'motivate': motivate,
        'form': form,
    })


def motiveaza_absenta(request, absenta_id):
    absenta = get_object_or_404(Absenta, id=absenta_id)
    absenta.status = 'motivata' if absenta.status == 'nemotivata' else 'nemotivata'
    if request.POST.get('motiv'):
        absenta.motiv = request.POST.get('motiv')
    absenta.save()
    messages.success(request, f"Status absență actualizat: {absenta.get_status_display()}.")
    return redirect(request.META.get('HTTP_REFERER', 'lista_absente'))


def sterge_absenta(request, absenta_id):
    absenta = get_object_or_404(Absenta, id=absenta_id)
    absenta.delete()
    messages.info(request, "Absența a fost ștearsă.")
    return redirect(request.META.get('HTTP_REFERER', 'lista_absente'))


def orar_view(request):
    elev, an = _get_context_base(request)
    if not elev or not an:
        return redirect('setari')

    max_zile = _get_zile_studiu()

    if request.method == 'POST':
        form = OrarForm(request.POST, elev=elev, an_scolar=an)
        if form.is_valid():
            ora = form.save(commit=False)
            ora.elev = elev
            ora.an_scolar = an
            ora.save()
            messages.success(request, "Ora a fost adăugată în orar.")
            return redirect('orar')
    else:
        form = OrarForm(elev=elev, an_scolar=an)

    form.fields['zi_saptamana'].choices = [
        c for c in form.fields['zi_saptamana'].choices if not str(c[0]).isdigit() or int(c[0]) <= max_zile
    ]

    filtru_sapt = request.GET.get('sapt', 'toate')
    qs_base = Orar.objects.filter(elev=elev, an_scolar=an, zi_saptamana__lte=max_zile).select_related('materie')
    if filtru_sapt in ('impara', 'para'):
        qs_base = qs_base.filter(saptamana_tip__in=('toate', filtru_sapt))

    toate_orele = list(qs_base)

    # Calcul axa timpului proporțională (începe de la prima oră configurată, ex: 06:00 sau 08:00)
    if toate_orele:
        min_ora = min(o.ora_start.hour for o in toate_orele)
        max_min_total = max(o.ora_sfarsit.hour * 60 + o.ora_sfarsit.minute for o in toate_orele)
        max_ora = min(24, (max_min_total + 59) // 60)
        if max_ora <= min_ora:
            max_ora = min_ora + 1
    else:
        min_ora, max_ora = 8, 14

    start_min_zi = min_ora * 60
    px_per_hour = 88  # 88px per oră (60 min) => proporțional la minut

    ore_axa = []
    for idx, h in enumerate(range(min_ora, max_ora + 1)):
        ore_axa.append({
            'ora': f"{h:02d}:00",
            'top_px': idx * px_per_hour,
            'is_last': (h == max_ora),
        })

    timeline_height = (max_ora - min_ora) * px_per_hour

    zile_def = [
        (1, 'Luni'), (2, 'Marți'), (3, 'Miercuri'), (4, 'Joi'),
        (5, 'Vineri'), (6, 'Sâmbătă'), (7, 'Duminică')
    ][:max_zile]

    zile = []
    for zi_num, zi_nume in zile_def:
        ore_zi = [o for o in toate_orele if o.zi_saptamana == zi_num]
        blocuri = []
        for o in ore_zi:
            s_min = o.ora_start.hour * 60 + o.ora_start.minute
            e_min = o.ora_sfarsit.hour * 60 + o.ora_sfarsit.minute
            durata = max(25, e_min - s_min)
            top_px = int(round((s_min - start_min_zi) * px_per_hour / 60.0))
            height_px = max(36, int(round(durata * px_per_hour / 60.0)) - 2)
            blocuri.append({
                'obj': o,
                'top_px': top_px,
                'height_px': height_px,
                'compact': height_px < 56,
            })
        zile.append((zi_num, zi_nume, blocuri))

    tip_azi, nr_azi = _tip_saptamana_data(an, timezone.localdate())

    return render(request, 'catalog/orar.html', {
        'zile': zile,
        'max_zile': max_zile,
        'ore_axa': ore_axa,
        'timeline_height': timeline_height,
        'min_ora': min_ora,
        'px_per_hour': px_per_hour,
        'form': form,
        'materii_elev': Materie.objects.filter(elev=elev, an_scolar=an, activa=True),
        'filtru_sapt': filtru_sapt,
        'sapt_curenta_label': f"Săptămâna {nr_azi} ({'Impară' if tip_azi == 'impara' else 'Pară'})",
    })


def editeaza_ora(request, ora_id):
    elev, an = _get_context_base(request)
    ora = get_object_or_404(Orar, id=ora_id)
    if request.method == 'POST':
        form = OrarForm(request.POST, instance=ora, elev=elev, an_scolar=an)
        if form.is_valid():
            form.save()
            messages.success(request, "Ora a fost actualizată în orar!")
        else:
            messages.error(request, "Nu s-a putut actualiza ora. Verifică intervalul orar.")
    return redirect('orar')


def sterge_ora(request, ora_id):
    ora = get_object_or_404(Orar, id=ora_id)
    ora.delete()
    messages.info(request, "Ora a fost eliminată din orar.")
    return redirect('orar')


def setari_view(request):
    elev, an = _get_context_base(request)

    if request.method == 'POST':
        actiune = request.POST.get('actiune')

        if actiune == 'adauga_copil':
            f = ElevForm(request.POST, request.FILES)
            if f.is_valid():
                nou_elev = f.save()
                request.session['elev_selectat_id'] = nou_elev.id
                messages.success(request, f"Profilul pentru {nou_elev.prenume} a fost creat!")
                return redirect('setari')

        elif actiune == 'adauga_materie' and elev and an:
            f = MaterieForm(request.POST)
            if f.is_valid():
                mat = f.save(commit=False)
                mat.elev = elev
                mat.an_scolar = an
                mat.save()
                messages.success(request, f"Materia {mat.nume} a fost adăugată.")
                return redirect('setari')

        elif actiune == 'adauga_eveniment' and an:
            f = EvenimentCalendarForm(request.POST)
            if f.is_valid():
                ev = f.save(commit=False)
                ev.an_scolar = an
                ev.save()
                messages.success(request, f"Evenimentul „{ev.titlu}” a fost adăugat în calendar.")
                return redirect('setari')

        elif actiune == 'adauga_modul' and an:
            f = ModulForm(request.POST)
            if f.is_valid():
                m = f.save(commit=False)
                m.an_scolar = an
                m.save()
                messages.success(request, f"{m.nume} a fost salvat.")
                return redirect('setari')

        elif actiune == 'editeaza_an' and an:
            f = AnScolarForm(request.POST, instance=an)
            if f.is_valid():
                f.save()
                messages.success(request, "Setările anului școlar au fost actualizate.")
                return redirect('setari')

    context = {
        'elevi': Elev.objects.all(),
        'elev_form': ElevForm(),
        'edit_elev_form': ElevForm(instance=elev) if elev else None,
        'materii': Materie.objects.filter(elev=elev, an_scolar=an) if (elev and an) else [],
        'materie_form': MaterieForm(),
        'evenimente': EvenimentCalendar.objects.filter(an_scolar=an) if an else [],
        'eveniment_form': EvenimentCalendarForm(),
        'module': Modul.objects.filter(an_scolar=an) if an else [],
        'modul_form': ModulForm(),
        'an_form': AnScolarForm(instance=an) if an else AnScolarForm(),
        'securitate': SetariSecuritate.get_solo(),
        'adservio_state_exists': get_default_state_file().exists(),
        'adservio_state_path': str(get_default_state_file()),
    }
    return render(request, 'catalog/setari.html', context)


def editeaza_copil(request, elev_id):
    elev = get_object_or_404(Elev, id=elev_id)
    if request.method == 'POST':
        form = ElevForm(request.POST, request.FILES, instance=elev)
        if form.is_valid():
            form.save()
            request.session['elev_selectat_id'] = elev.id
            messages.success(request, f"Datele pentru {elev.prenume} au fost actualizate!")
    return redirect('setari')


def sterge_copil(request, elev_id):
    elev = get_object_or_404(Elev, id=elev_id)
    if Elev.objects.count() <= 1:
        messages.error(request, "Trebuie să existe cel puțin un profil de copil în aplicație.")
    else:
        elev.delete()
        messages.info(request, "Profilul a fost șters.")
    return redirect('setari')


def editeaza_materie(request, materie_id):
    mat = get_object_or_404(Materie, id=materie_id)
    if request.method == 'POST':
        form = MaterieForm(request.POST, instance=mat)
        if form.is_valid():
            form.save()
            messages.success(request, f"Materia „{mat.nume}” a fost actualizată!")
    return redirect('setari')


def sterge_materie(request, materie_id):
    mat = get_object_or_404(Materie, id=materie_id)
    mat.delete()
    messages.info(request, "Materia a fost ștearsă.")
    return redirect('setari')


def editeaza_modul(request, modul_id):
    mod = get_object_or_404(Modul, id=modul_id)
    if request.method == 'POST':
        form = ModulForm(request.POST, instance=mod)
        if form.is_valid():
            form.save()
            messages.success(request, f"{mod.nume} a fost actualizat!")
    return redirect('setari')


def sterge_modul(request, modul_id):
    mod = get_object_or_404(Modul, id=modul_id)
    mod.delete()
    messages.info(request, "Modulul a fost șters.")
    return redirect('setari')


def editeaza_eveniment(request, ev_id):
    ev = get_object_or_404(EvenimentCalendar, id=ev_id)
    if request.method == 'POST':
        form = EvenimentCalendarForm(request.POST, instance=ev)
        if form.is_valid():
            form.save()
            messages.success(request, f"Evenimentul „{ev.titlu}” a fost actualizat!")
    return redirect('setari')


def sterge_eveniment(request, ev_id):
    ev = get_object_or_404(EvenimentCalendar, id=ev_id)
    ev.delete()
    messages.info(request, "Evenimentul / vacanța a fost ștearsă.")
    return redirect('setari')



def sincronizeaza_adservio_acum(request):
    if request.method == 'POST':
        try:
            call_command('sync_adservio')
            sec = SetariSecuritate.get_solo()
            messages.success(request, f"Sincronizare Adservio finalizată! ({sec.adservio_ultimul_status})")
        except Exception as exc:
            messages.error(request, f"Sincronizarea Adservio a eșuat: {exc}")
    return redirect('setari')


def salveaza_config_adservio(request):
    if request.method == 'POST':
        sec = SetariSecuritate.get_solo()
        sec.adservio_sync_activ = request.POST.get('adservio_sync_activ') == 'on'
        ora_str = (request.POST.get('adservio_sync_ora') or '').strip()
        if ora_str:
            try:
                sec.adservio_sync_ora = datetime.strptime(ora_str, '%H:%M').time()
            except ValueError:
                messages.error(request, "Format oră invalid (folosește HH:MM, ex. 14:00).")
                return redirect('setari')
        sec.save(update_fields=['adservio_sync_activ', 'adservio_sync_ora'])
        messages.success(request, "Programarea sincronizării Adservio a fost salvată.")
    return redirect('setari')


def incarca_sesiune_adservio(request):
    if request.method == 'POST':
        f = request.FILES.get('state_file')
        if not f:
            messages.error(request, "Selectează fișierul adservio_state.json înainte de încărcare.")
            return redirect('setari')
        try:
            raw = f.read().decode('utf-8')
            parsed = json.loads(raw)
            cookies = parsed.get('cookies') if isinstance(parsed, dict) else None
            if not isinstance(cookies, list) or not any(c.get('name') == 'ADST' for c in cookies):
                messages.error(request, "Fișierul nu conține o sesiune Adservio validă (lipsește cookie-ul ADST).")
                return redirect('setari')
            target = get_default_state_file()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(raw, encoding='utf-8')
            messages.success(request, f"Sesiunea Adservio a fost actualizată în {target}.")
        except Exception as exc:
            messages.error(request, f"Fișier JSON invalid: {exc}")
    return redirect('setari')
