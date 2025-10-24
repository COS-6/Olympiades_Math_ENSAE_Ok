from django.contrib import admin
from django.contrib.auth.hashers import make_password
from .models import Ecole

@admin.register(Ecole)
class EcoleAdmin(admin.ModelAdmin):
    list_display = ['nom', 'region', 'commune', 'code_unique', 'statut', 'nombre_eleves', 'annee_participation']
    list_filter = ['statut', 'region', 'annee_participation']
    search_fields = ['nom', 'code_unique', 'email', 'commune']
    readonly_fields = ['code_unique', 'date_creation']
    
    fieldsets = (
        ('Informations générales', {
            'fields': ('nom', 'region', 'departement', 'commune')
        }),
        ('Contact', {
            'fields': ('email', 'telephone')
        }),
        ('Authentification', {
            'fields': ('code_unique', 'mot_de_passe')
        }),
        ('Statut', {
            'fields': ('statut', 'annee_participation', 'date_creation')
        }),
    )
    
    def save_model(self, request, obj, form, change):
        if not change or 'mot_de_passe' in form.changed_data:
            if not obj.mot_de_passe.startswith('pbkdf2_'):
                obj.mot_de_passe = make_password(obj.mot_de_passe)
        super().save_model(request, obj, form, change)
