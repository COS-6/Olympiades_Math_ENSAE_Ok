from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, render

from accounts.roles import est_organisation
from administration.context_processors import _annee_active
from schools.models import Ecole
from students.models import Eleve

from .models import Publication


def home(request):
    """Page d'accueil publique (sans connexion)."""
    publications = Publication.objects.visibles().select_related('auteur')
    a_la_une = list(publications[:6])
    avis_ouvert = (
        publications.filter(categorie=Publication.AVIS_CONCOURS).order_by('-date_publication').first()
    )

    annee = _annee_active()
    annee_num = annee.annee if annee else None
    chiffres = None
    if annee_num:
        eleves = Eleve.objects.filter(annee_participation=annee_num).exclude(statut_validation='rejete')
        lycees = Ecole.objects.filter(participations__annee=annee_num, statut='actif')
        chiffres = {
            'lycees': lycees.count(),
            'candidats': eleves.count(),
            'regions': lycees.values('region').distinct().count(),
        }

    return render(request, 'public/home.html', {
        'a_la_une': a_la_une,
        'avis_ouvert': avis_ouvert,
        'annee': annee,
        'chiffres': chiffres,
    })


def liste(request):
    """Toutes les publications, filtrables par catégorie."""
    categorie = request.GET.get('categorie', '')
    publications = Publication.objects.visibles()
    categories_valides = dict(Publication.CATEGORIE_CHOICES)
    if categorie in categories_valides:
        publications = publications.filter(categorie=categorie)
    else:
        categorie = ''

    comptes = {
        ligne['categorie']: ligne['n']
        for ligne in Publication.objects.visibles().order_by().values('categorie').annotate(n=Count('id'))
    }
    categories = [(code, label, comptes.get(code, 0)) for code, label in Publication.CATEGORIE_CHOICES]

    page = Paginator(publications, 9).get_page(request.GET.get('page'))
    return render(request, 'public/liste.html', {
        'page': page,
        'categorie': categorie,
        'categorie_label': categories_valides.get(categorie, ''),
        'categories': categories,
    })


def detail(request, slug):
    """Une publication. Les brouillons ne sont visibles que par l'administration."""
    qs = Publication.objects.all() if est_organisation(request.user) else Publication.objects.visibles()
    publication = get_object_or_404(qs, slug=slug)
    autres = Publication.objects.visibles().exclude(pk=publication.pk)[:3]
    return render(request, 'public/detail.html', {'publication': publication, 'autres': autres})


def confidentialite(request):
    """Information sur le traitement des données personnelles."""
    return render(request, 'public/confidentialite.html', {
        'duree_conservation': settings.DUREE_CONSERVATION_ANNEES,
    })
