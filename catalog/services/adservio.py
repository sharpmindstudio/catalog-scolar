import os
from datetime import date, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_URL = "https://www.adservio.ro"


def get_default_state_file() -> Path:
    env_path = os.environ.get("ADSERVIO_STATE_FILE")
    if env_path:
        return Path(env_path)
    docker_data = Path("/app/data")
    if docker_data.exists() and docker_data.is_dir():
        return docker_data / "adservio_state.json"
    return Path("adservio_state.json")


class AdservioClient:
    def __init__(self, username: str = "", password: str = "", state_file: Path | None = None, headless: bool = True):
        self.username = username
        self.password = password
        self.state_file = state_file or get_default_state_file()
        self.headless = headless

    def _has_valid_session(self, context, asc_id: int = 32) -> bool:
        try:
            resp = context.request.get(f"{BASE_URL}/api/v2/ani/periods?sanAscID={asc_id}")
            return resp.status == 200
        except Exception:
            return False

    def _ensure_session(self, playwright, asc_id: int = 32):
        print(f"[Adservio] Pornesc Chromium (headless={self.headless})...", flush=True)
        launch_kwargs = {"headless": self.headless}
        if Path("/usr/bin/chromium").exists():
            launch_kwargs["executable_path"] = "/usr/bin/chromium"
        browser = playwright.chromium.launch(**launch_kwargs)
        context_kwargs = {}
        if self.state_file.exists():
            print(f"[Adservio] Încarc sesiunea din {self.state_file}...", flush=True)
            context_kwargs["storage_state"] = str(self.state_file)

        context = browser.new_context(**context_kwargs)
        page = context.new_page()

        if not self._has_valid_session(context, asc_id=asc_id):
            if self.headless:
                browser.close()
                raise RuntimeError(
                    "Sesiunea Adservio a expirat sau lipsește. Rulează local cu --headed și încarcă adservio_state.json în Setări."
                )

            print("[Adservio] Sesiune expirată/lipsă. Deschid Adservio pentru autentificare...", flush=True)
            resp_nav = page.goto(f"{BASE_URL}/ro/login", wait_until="domcontentloaded")
            if resp_nav and resp_nav.status == 404:
                page.goto(BASE_URL, wait_until="domcontentloaded")

            page.wait_for_timeout(1500)
            try:
                user_input = page.locator(
                    'input[type="text"], input[type="email"], input[name="username"], input[name="email"]'
                ).first
                pass_input = page.locator('input[type="password"]').first
                if user_input.is_visible(timeout=2000) and pass_input.is_visible(timeout=2000):
                    user_input.fill(self.username)
                    pass_input.fill(self.password)
            except Exception:
                pass

            print("[Adservio] Aștept finalizarea autentificării în fereastra Chromium (max 120s)...", flush=True)
            authenticated = False
            for _ in range(60):
                cookies = {c["name"]: c["value"] for c in context.cookies()}
                if "ADST" in cookies and self._has_valid_session(context, asc_id=asc_id):
                    authenticated = True
                    break
                page.wait_for_timeout(2000)

            if not authenticated:
                browser.close()
                raise TimeoutError("Autentificarea în Adservio nu a fost finalizată în 120 de secunde.")

            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            context.storage_state(path=str(self.state_file))
            print(f"[Adservio] Sesiune salvată în {self.state_file}.", flush=True)

        return browser, context

    def _get_json(self, context, path: str):
        resp = context.request.get(f"{BASE_URL}{path}")
        if not resp.ok:
            raise RuntimeError(f"Eroare API Adservio ({resp.status}) la {path}: {resp.text()[:300]}")
        return resp.json()

    def fetch_catalog_data(
        self,
        elev_id: int,
        clasa_id: int,
        asc_id: int = 32,
        ref_date: date | None = None,
        include_periods: bool = False,
    ) -> dict:
        ref = ref_date or date.today()
        monday_w1 = ref - timedelta(days=ref.weekday())
        sunday_w1 = monday_w1 + timedelta(days=6)
        monday_w2 = monday_w1 + timedelta(days=7)
        sunday_w2 = monday_w2 + timedelta(days=6)

        with sync_playwright() as p:
            browser, context = self._ensure_session(p, asc_id=asc_id)
            try:
                repartizare = self._get_json(
                    context,
                    f"/api/v2/elevi/repartizare?elevID={elev_id}&clID={clasa_id}"
                    f"&cuNote=1&cuAbsente=1&cuMedii=1&cuActivitate=1",
                )

                tt_w1 = self._get_json(
                    context,
                    f"/api/v2/timetables/activities/period?startDate={monday_w1.isoformat()}"
                    f"&endDate={sunday_w1.isoformat()}&clIds={clasa_id}&elevID={elev_id}&_limit=-1",
                )
                tt_w2 = self._get_json(
                    context,
                    f"/api/v2/timetables/activities/period?startDate={monday_w2.isoformat()}"
                    f"&endDate={sunday_w2.isoformat()}&clIds={clasa_id}&elevID={elev_id}&_limit=-1",
                )

                periods = []
                if include_periods:
                    periods = self._get_json(context, f"/api/v2/ani/periods?sanAscID={asc_id}").get("data", [])

                return {
                    "repartizare": repartizare if isinstance(repartizare, list) else repartizare.get("data", []),
                    "timetable_weeks": [tt_w1.get("data", {}), tt_w2.get("data", {})],
                    "periods": periods,
                }
            finally:
                browser.close()
