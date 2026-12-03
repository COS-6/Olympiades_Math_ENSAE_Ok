from django.contrib import admin
from .models import Correcteur, EchecConnexion

@admin.register(Correcteur)
class CorrecteurAdmin(admin.ModelAdmin):
    list_display = ['nom', 'prenom', 'email', 'specialite', 'nombre_notes']
    search_fields = ['nom', 'prenom', 'email', 'specialite']
    
    fieldsets = (
        ('Informations personnelles', {
            'fields': ('user', 'nom', 'prenom', 'email', 'telephone')
        }),
        ('Professionnel', {
            'fields': ('specialite',)
        }),
    )

@admin.register(EchecConnexion)
class EchecConnexionAdmin(admin.ModelAdmin):
    list_display = ['identifiant', 'adresse_ip', 'date']
    search_fields = ['identifiant', 'adresse_ip']
    readonly_fields = ['identifiant', 'adresse_ip', 'date']
