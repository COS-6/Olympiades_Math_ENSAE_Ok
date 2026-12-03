from django.contrib import admin

from .models import Publication


@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    list_display = ['titre', 'categorie', 'statut', 'epingle', 'date_publication']
    list_filter = ['categorie', 'statut', 'epingle']
    search_fields = ['titre', 'resume', 'contenu']
    date_hierarchy = 'date_publication'
