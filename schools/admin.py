from django.contrib import admin

from .models import Ecole, Participation


class ParticipationInline(admin.TabularInline):
    model = Participation
    extra = 0
    readonly_fields = ['date_inscription']


@admin.register(Ecole)
class EcoleAdmin(admin.ModelAdmin):
    list_display = ['nom', 'region', 'commune', 'code_unique', 'statut', 'nombre_eleves']
    list_filter = ['statut', 'region', 'participations__annee']
    search_fields = ['nom', 'code_unique', 'email', 'commune']
    readonly_fields = ['code_unique', 'user', 'date_creation']
    inlines = [ParticipationInline]
    fieldsets = (
        ('Informations générales', {'fields': ('nom', 'region', 'departement', 'commune')}),
        ('Contact', {'fields': ('email', 'telephone')}),
        ('Accès', {'fields': ('code_unique', 'user', 'statut', 'date_creation'),
                   'description': "Le mot de passe se gère depuis l'espace Administration › Lycées."}),
    )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        obj.creer_ou_synchroniser_compte()


@admin.register(Participation)
class ParticipationAdmin(admin.ModelAdmin):
    list_display = ['ecole', 'annee', 'date_inscription']
    list_filter = ['annee']
    search_fields = ['ecole__nom']
