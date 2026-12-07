from .models import Elev, AnScolar


def global_catalog_context(request):
    elevi = Elev.objects.all()
    an_activ = AnScolar.objects.filter(este_activ=True).first() or AnScolar.objects.first()

    elev_selectat_id = request.session.get('elev_selectat_id')
    elev_curent = None
    if elev_selectat_id:
        elev_curent = elevi.filter(id=elev_selectat_id).first()
    if not elev_curent:
        elev_curent = elevi.filter(este_implicit=True).first() or elevi.first()
        if elev_curent:
            request.session['elev_selectat_id'] = elev_curent.id

    return {
        'toti_elevii': elevi,
        'elev_curent': elev_curent,
        'an_activ': an_activ,
    }
