from django.contrib import admin
from .models import Correcteur, Profile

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

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'role', 'telephone', 'date_creation']
    list_filter = ['role']
    search_fields = ['user__username', 'user__email']
