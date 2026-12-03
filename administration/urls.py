from django.urls import path

from . import views

app_name = 'administration'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),

    path('lycees/', views.ecoles, name='ecoles'),
    path('lycees/nouveau/', views.ecole_create, name='ecole_create'),
    path('lycees/<int:pk>/', views.ecole_detail, name='ecole_detail'),
    path('lycees/<int:pk>/modifier/', views.ecole_edit, name='ecole_edit'),
    path('lycees/<int:pk>/statut/', views.ecole_toggle, name='ecole_toggle'),
    path('lycees/<int:pk>/mot-de-passe/', views.ecole_reset_password, name='ecole_reset_password'),
    path('lycees/<int:pk>/participation/', views.ecole_participation, name='ecole_participation'),

    path('candidats/', views.eleves, name='eleves'),
    path('candidats/action/', views.eleves_action, name='eleves_action'),

    path('correcteurs/', views.correcteurs, name='correcteurs'),
    path('correcteurs/nouveau/', views.correcteur_create, name='correcteur_create'),
    path('correcteurs/<int:pk>/modifier/', views.correcteur_edit, name='correcteur_edit'),
    path('correcteurs/<int:pk>/statut/', views.correcteur_toggle, name='correcteur_toggle'),
    path('correcteurs/<int:pk>/mot-de-passe/', views.correcteur_reset_password, name='correcteur_reset_password'),

    path('publications/', views.publications, name='publications'),
    path('publications/nouvelle/', views.publication_create, name='publication_create'),
    path('publications/<int:pk>/modifier/', views.publication_edit, name='publication_edit'),
    path('publications/<int:pk>/supprimer/', views.publication_delete, name='publication_delete'),

    path('editions/', views.annees, name='annees'),
    path('editions/<int:pk>/modifier/', views.annee_edit, name='annee_edit'),
    path('editions/<int:pk>/activer/', views.annee_activer, name='annee_activer'),
    path('editions/<int:pk>/reconduire/', views.annee_reconduire, name='annee_reconduire'),

    path('equipe/', views.equipe, name='equipe'),
    path('equipe/nouveau/', views.membre_create, name='membre_create'),
    path('equipe/<int:pk>/modifier/', views.membre_edit, name='membre_edit'),
    path('equipe/<int:pk>/statut/', views.membre_toggle, name='membre_toggle'),
    path('equipe/<int:pk>/mot-de-passe/', views.membre_reset_password, name='membre_reset_password'),
]
