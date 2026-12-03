from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('school-login/', views.school_login_view, name='school_login'),
    path('change-password/', views.change_password, name='change_password'),
    path('mot-de-passe-oublie/', views.MotDePasseOublieView.as_view(), name='password_reset'),
    path('mot-de-passe-oublie/envoye/', views.MotDePasseEnvoyeView.as_view(), name='password_reset_done'),
    path('reinitialiser/<uidb64>/<token>/', views.NouveauMotDePasseView.as_view(), name='password_reset_confirm'),
    path('reinitialiser/termine/', views.MotDePasseModifieView.as_view(), name='password_reset_complete'),
]
