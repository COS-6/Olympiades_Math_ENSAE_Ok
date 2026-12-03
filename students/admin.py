from django.contrib import admin
from .models import Eleve

@admin.register(Eleve)
class EleveAdmin(admin.ModelAdmin):
    list_display = ['code_eleve', 'nom', 'prenom', 'classe', 'serie', 'ecole', 'statut_validation', 'annee_participation']
    list_filter = ['statut_validation', 'classe', 'serie', 'annee_participation', 'ecole__region']
    search_fields = ['code_eleve', 'nom', 'prenom', 'email', 'ecole__nom']
    readonly_fields = ['code_eleve', 'date_inscription', 'date_validation', 'valide_par']
    
    fieldsets = (
        ('Identification', {
            'fields': ('code_eleve', 'nom', 'prenom', 'date_naissance', 'lieu_naissance')
        }),
        ('Scolarité', {
            'fields': ('classe', 'serie', 'ecole', 'annee_participation')
        }),
        ('Contact', {
            'fields': ('telephone', 'email')
        }),
        ('Validation', {
            'fields': ('statut_validation', 'motif_rejet', 'date_inscription', 'date_validation', 'valide_par')
        }),
    )
    
    actions = ['valider_eleves', 'rejeter_eleves']
    
    def valider_eleves(self, request, queryset):
        from django.utils import timezone
        updated = queryset.update(statut_validation='valide', date_validation=timezone.now(), valide_par=request.user, motif_rejet='')
        self.message_user(request, f"{updated} élève(s) validé(s) avec succès.")
    valider_eleves.short_description = "Valider les élèves sélectionnés"
    
    def rejeter_eleves(self, request, queryset):
        from django.utils import timezone
        updated = queryset.update(statut_validation='rejete', date_validation=timezone.now(), valide_par=request.user)
        self.message_user(request, f"{updated} élève(s) rejeté(s).")
    rejeter_eleves.short_description = "Rejeter les élèves sélectionnés"
