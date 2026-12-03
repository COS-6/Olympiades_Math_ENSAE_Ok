from django.contrib import admin
from .models import Note, AssignationCorrecteur, Annee
from accounts.models import Correcteur
from students.models import Eleve

@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ['eleve', 'note', 'rang_niveau', 'classe', 'correcteur', 'annee', 'date_saisie']
    list_filter = ['classe', 'annee', 'correcteur']
    search_fields = ['eleve__nom', 'eleve__prenom', 'eleve__code_eleve']
    readonly_fields = ['classe', 'annee', 'date_saisie', 'date_modification']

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

@admin.register(AssignationCorrecteur)
class AssignationCorrecteurAdmin(admin.ModelAdmin):
    list_display = ['correcteur', 'eleve', 'annee', 'date_assignation']
    list_filter = ['correcteur', 'annee', 'date_assignation']
    search_fields = ['correcteur__user__username', 'eleve__nom', 'eleve__prenom']
    list_per_page = 20

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "correcteur":
            kwargs["queryset"] = Correcteur.objects.all().select_related('user')
        elif db_field.name == "eleve":
            kwargs["queryset"] = Eleve.objects.filter(statut_validation='valide')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

@admin.register(Annee)
class AnneeAdmin(admin.ModelAdmin):
    list_display = ['annee', 'date_debut', 'date_fin', 'active', 'statut_badge']
    list_filter = ['active']
    list_editable = ['active']  # Permet de changer directement depuis la liste
    ordering = ['-annee']

    def statut_badge(self, obj):
        if obj.active:
            return "✅ ACTIVE"
        return "—"
    statut_badge.short_description = "Statut"

    actions = ['activer_annee']

    def activer_annee(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "⚠️ Sélectionnez une seule année à activer.", level='warning')
            return

        # Désactiver toutes les années
        Annee.objects.update(active=False)
        # Activer l'année sélectionnée
        queryset.update(active=True)
        self.message_user(request, f"✅ Année {queryset.first().annee} activée.")

    activer_annee.short_description = "Activer cette année"