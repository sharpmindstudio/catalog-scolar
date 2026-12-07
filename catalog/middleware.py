import time
from django.shortcuts import redirect
from django.urls import reverse
from .models import SetariSecuritate

PIN_SESSION_DURATION = 30 * 60  # 30 minute


class PinProtectionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path

        # Rute publice (Dashboard, schimbare copil, api detalii zi, pagina de PIN, static/media)
        rute_publice = (
            path == '/'
            or path.startswith('/schimba-elev/')
            or path.startswith('/api/zi/')
            or path.startswith('/pin/')
            or path.startswith('/static/')
            or path.startswith('/media/')
        )

        if not rute_publice:
            try:
                sec = SetariSecuritate.get_solo()
                if sec.pin_activ:
                    auth_at = request.session.get('pin_autentificat_la')
                    acum = time.time()
                    if not auth_at or (acum - float(auth_at)) > PIN_SESSION_DURATION:
                        request.session.pop('pin_autentificat_la', None)
                        next_url = request.get_full_path()
                        return redirect(f"{reverse('verifica_pin')}?next={next_url}")
            except Exception:
                pass

        return self.get_response(request)
