from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('pin/', views.verifica_pin, name='verifica_pin'),
    path('pin/blocheaza/', views.blocheaza_pin, name='blocheaza_pin'),
    path('schimba-elev/<int:elev_id>/', views.schimba_elev, name='schimba_elev'),
    path('note/', views.lista_note, name='lista_note'),
    path('note/editeaza/<int:nota_id>/', views.editeaza_nota, name='editeaza_nota'),
    path('note/sterge/<int:nota_id>/', views.sterge_nota, name='sterge_nota'),
    path('absente/', views.lista_absente, name='lista_absente'),
    path('absente/motiveaza/<int:absenta_id>/', views.motiveaza_absenta, name='motiveaza_absenta'),
    path('absente/sterge/<int:absenta_id>/', views.sterge_absenta, name='sterge_absenta'),
    path('orar/', views.orar_view, name='orar'),
    path('orar/editeaza/<int:ora_id>/', views.editeaza_ora, name='editeaza_ora'),
    path('orar/sterge/<int:ora_id>/', views.sterge_ora, name='sterge_ora'),
    path('setari/', views.setari_view, name='setari'),
    path('setari/pin/', views.salveaza_pin, name='salveaza_pin'),
    path('setari/adservio/sync/', views.sincronizeaza_adservio_acum, name='sincronizeaza_adservio_acum'),
    path('setari/adservio/config/', views.salveaza_config_adservio, name='salveaza_config_adservio'),
    path('setari/adservio/sesiune/', views.incarca_sesiune_adservio, name='incarca_sesiune_adservio'),
    path('setari/copil/<int:elev_id>/editeaza/', views.editeaza_copil, name='editeaza_copil'),
    path('setari/copil/<int:elev_id>/sterge/', views.sterge_copil, name='sterge_copil'),
    path('setari/materie/<int:materie_id>/editeaza/', views.editeaza_materie, name='editeaza_materie'),
    path('setari/materie/<int:materie_id>/sterge/', views.sterge_materie, name='sterge_materie'),
    path('setari/modul/<int:modul_id>/editeaza/', views.editeaza_modul, name='editeaza_modul'),
    path('setari/modul/<int:modul_id>/sterge/', views.sterge_modul, name='sterge_modul'),
    path('setari/eveniment/<int:ev_id>/editeaza/', views.editeaza_eveniment, name='editeaza_eveniment'),
    path('setari/eveniment/<int:ev_id>/sterge/', views.sterge_eveniment, name='sterge_eveniment'),
    path('api/zi/<str:data_str>/', views.detalii_zi_api, name='detalii_zi_api'),
]

