from django.contrib import admin
from .models import Note

@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ['eleve', 'note', 'rang_niveau', 'classe', 'correcteur', 'annee', 'date_saisie']
    list_filter = ['classe', 'annee', 'correcteur']
    search_fields = ['eleve__nom', 'eleve__prenom', 'eleve__code_eleve']
    readonly_fields = ['date_saisie', 'date_modification']
    
    fieldsets = (
        ('Élève et Note', {
            'fields': ('eleve', 'note', 'rang_niveau')
        }),
        ('Correction', {
            'fields': ('correcteur', 'classe', 'annee', 'commentaire')
        }),
        ('Dates', {
            'fields': ('date_saisie', 'date_modification')
        }),
    )
    
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        # Recalculer les rangs après sauvegarde
        Note.calculer_rang(obj.classe, obj.annee)
