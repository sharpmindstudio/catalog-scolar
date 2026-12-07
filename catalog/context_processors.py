import time
from .models import Elev, AnScolar, SetariSecuritate


def global_catalog_context(request):
    elevi = Elev.objects.all()
    elev_id = request.session.get('elev_selectat_id')
    elev_curent = None

    if elev_id:
        elev_curent = elevi.filter(id=elev_id).first()
    if not elev_curent:
        elev_curent = elevi.filter(este_implicit=True).first() or elevi.first()
        if elev_curent:
            request.session['elev_selectat_id'] = elev_curent.id

    an_activ = AnScolar.objects.filter(este_activ=True).first() or AnScolar.objects.first()

    pin_activ = False
    pin_deblocat = True
    try:
        sec = SetariSecuritate.get_solo()
        pin_activ = sec.pin_activ
        if pin_activ:
            auth_at = request.session.get('pin_autentificat_la')
            pin_deblocat = bool(auth_at and (time.time() - float(auth_at)) <= 1800)
    except Exception:
        pass

    return {
        'toti_elevii': elevi,
        'elev_curent': elev_curent,
        'an_activ': an_activ,
        'pin_activ': pin_activ,
        'pin_deblocat': pin_deblocat,
    }


catalog_context = global_catalog_context
