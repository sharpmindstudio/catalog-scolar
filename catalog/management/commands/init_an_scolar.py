from datetime import date
from django.core.management.base import BaseCommand
from catalog.models import Elev, AnScolar, Modul, EvenimentCalendar, Materie


class Command(BaseCommand):
    help = 'Inițializează un profil de copil, anul școlar 2026-2027, modulele, vacanțele și materiile standard.'

    def handle(self, *args, **options):
        from catalog.models import Elev, AnScolar
        if Elev.objects.exists() and AnScolar.objects.exists():
            self.stdout.write('Datele initiale exista deja. Se sare peste initializare.')
            return
        elev, _ = Elev.objects.get_or_create(
            prenume="Mara",
            nume="Exemplu",
            defaults={
                'scoala': 'Școala Gimnazială',
                'clasa': 'Clasa a III-a',
                'diriginte': 'Înv. Popescu Elena',
                'culoare_accent': '#3b82f6',
                'este_implicit': True,
            }
        )

        an, _ = AnScolar.objects.get_or_create(
            nume="2026-2027",
            defaults={
                'data_start': date(2026, 9, 7),
                'data_sfarsit': date(2027, 6, 18),
                'este_activ': True,
                'prag_absente_purtare': 20,
                'rotunjire_medie': True,
            }
        )

        module_data = [
            (1, "Modulul 1", date(2026, 9, 7), date(2026, 10, 23)),
            (2, "Modulul 2", date(2026, 11, 2), date(2026, 12, 22)),
            (3, "Modulul 3", date(2027, 1, 11), date(2027, 2, 19)),
            (4, "Modulul 4", date(2027, 3, 1), date(2027, 4, 23)),
            (5, "Modulul 5", date(2027, 5, 5), date(2027, 6, 18)),
        ]
        for nr, nume_m, d_start, d_end in module_data:
            Modul.objects.get_or_create(
                an_scolar=an, numar=nr,
                defaults={'nume': nume_m, 'data_start': d_start, 'data_sfarsit': d_end}
            )

        evenimente_data = [
            ("Vacanța de toamnă", "vacanta", date(2026, 10, 24), date(2026, 11, 1)),
            ("Sfântul Andrei (Zi liberă)", "sarbatoare", date(2026, 11, 30), date(2026, 11, 30)),
            ("Ziua Națională a României", "sarbatoare", date(2026, 12, 1), date(2026, 12, 1)),
            ("Vacanța de iarnă", "vacanta", date(2026, 12, 23), date(2027, 1, 10)),
            ("Ziua Unirii Principatelor", "sarbatoare", date(2027, 1, 24), date(2027, 1, 24)),
            ("Vacanța de schi / mobilă", "vacanta", date(2027, 2, 20), date(2027, 2, 28)),
            ("Vacanța de primăvară (Paște)", "vacanta", date(2027, 4, 24), date(2027, 5, 4)),
            ("Ziua Copilului (Zi liberă)", "sarbatoare", date(2027, 6, 1), date(2027, 6, 1)),
            ("Vacanța de vară", "vacanta", date(2027, 6, 19), date(2027, 9, 5)),
        ]
        for titlu, tip, d_start, d_end in evenimente_data:
            EvenimentCalendar.objects.get_or_create(
                an_scolar=an, titlu=titlu, data_start=d_start,
                defaults={'tip': tip, 'data_sfarsit': d_end}
            )

        materii_default = [
            ("Limba și literatura română", "ROM", "#3b82f6", "numeric"),
            ("Matematică", "MATE", "#10b981", "numeric"),
            ("Limba engleză", "ENGL", "#8b5cf6", "numeric"),
            ("Științe ale naturii", "STII", "#f59e0b", "numeric"),
            ("Istorie / Geografie", "IST", "#ec4899", "numeric"),
            ("Educație fizică și sport", "SPORT", "#06b6d4", "numeric"),
            ("Muzică și mișcare", "MUZ", "#f97316", "numeric"),
            ("Arte vizuale și abilități practice", "AVAP", "#14b8a6", "numeric"),
        ]
        for nume_mat, presc, col, sist in materii_default:
            Materie.objects.get_or_create(
                elev=elev, an_scolar=an, nume=nume_mat,
                defaults={'prescurtare': presc, 'culoare': col, 'sistem_notare': sist}
            )

        self.stdout.write(self.style.SUCCESS("Inițializare completă! Datele de bază au fost create."))

