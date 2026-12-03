from django.urls import path
from . import views

app_name = 'grading'

urlpatterns = [
    path('', views.grading_dashboard, name='dashboard'),
    path('add/', views.add_note, name='add_note'),
    path('<int:pk>/edit/', views.edit_note, name='edit_note'),
    path('<int:pk>/delete/', views.delete_note, name='delete_note'),
    path('my-notes/', views.my_notes, name='my_notes'),

    # URLs pour les assignations
    path('assignations/', views.assignations_dashboard, name='assignations_dashboard'),
    path('assignations/distribuer/', views.distribuer_eleves, name='distribuer_eleves'),
    path('assignations/redistribuer/', views.redistribuer_eleves, name='redistribuer_eleves'),
    path('assignations/mes-eleves/', views.mes_eleves_assignes, name='mes_eleves'),
    path('assignations/<int:pk>/changer-correcteur/', views.changer_correcteur, name='changer_correcteur'),
    path('assignations/<int:pk>/supprimer/', views.supprimer_assignation, name='supprimer_assignation'),
    path('assignations/supprimer-toutes/', views.supprimer_toutes_assignations, name='supprimer_toutes_assignations'),
]