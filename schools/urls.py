from django.urls import path
from . import views

app_name = 'schools'

urlpatterns = [
    path('dashboard/', views.school_dashboard, name='dashboard'),
    path('profile/', views.school_profile, name='profile'),
    path('profile/edit/', views.edit_school_profile, name='edit_profile'),
]
