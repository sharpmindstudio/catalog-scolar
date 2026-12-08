import time
from datetime import datetime
from zoneinfo import ZoneInfo
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from catalog.models import SetariSecuritate

TZ_RO = ZoneInfo("Europe/Bucharest")


class Command(BaseCommand):
    help = "Rulează sincronizarea Adservio zilnic la ora configurată în Setări (implicit 14:00)"

    def handle(self, *args, **options):
        self.stdout.write("[Scheduler Adservio] Pornit (fus orar Europe/Bucharest).", flush=True)
        last_run_date = None

        while True:
            try:
                close_old_connections()
                sec = SetariSecuritate.get_solo()
                if sec.adservio_sync_activ and sec.adservio_sync_ora:
                    now_ro = datetime.now(TZ_RO)
                    target = sec.adservio_sync_ora
                    if (
                        now_ro.hour == target.hour
                        and now_ro.minute == target.minute
                        and last_run_date != now_ro.date()
                    ):
                        last_run_date = now_ro.date()
                        self.stdout.write(
                            f"[Scheduler Adservio] Pornesc sincronizarea zilnică ({now_ro.strftime('%Y-%m-%d %H:%M')})...",
                            flush=True,
                        )
                        call_command("sync_adservio")
            except Exception as exc:
                self.stderr.write(f"[Scheduler Adservio] Eroare: {exc}", flush=True)

            time.sleep(20)
