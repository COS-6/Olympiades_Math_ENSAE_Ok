from django.urls import path

from . import views

app_name = 'publications'

urlpatterns = [
    path('', views.home, name='home'),
    path('actualites/', views.liste, name='liste'),
    path('actualites/<slug:slug>/', views.detail, name='detail'),
    path('donnees-personnelles/', views.confidentialite, name='confidentialite'),
]
