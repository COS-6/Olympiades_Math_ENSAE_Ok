from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('school-login/', views.school_login_view, name='school_login'),
    path('change-password/', views.change_password, name='change_password'),
]
