"""
URL configuration for olympiades_config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('publications.urls')),
    path('tableau-de-bord/', include('dashboard.urls')),
    path('administration/', include('administration.urls')),
    path('accounts/', include('accounts.urls')),
    path('schools/', include('schools.urls')),
    path('students/', include('students.urls')),
    path('grading/', include('grading.urls')),
]

# Configuration pour servir les fichiers médias en développement
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

# Personnalisation de l'admin
admin.site.site_header = "Administration Olympiades ENSAE"
admin.site.site_title = "Olympiades ENSAE"
admin.site.index_title = "Tableau de bord administrateur"
