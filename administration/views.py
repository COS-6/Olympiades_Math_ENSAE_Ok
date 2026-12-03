"""Espace d'administration personnalisé.

Accès : groupe Organisation (tout), groupe Validateur (candidatures).
"""
from django.contrib import messages
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Correcteur
from accounts.roles import GROUPES_EQUIPE, organisation_requise, validation_requise
from grading.models import Annee, AssignationCorrecteur, Note
from publications.models import Publication
from schools.models import Ecole, Participation
from students.models import Eleve

from .context_processors import _annee_active
from .forms import AnneeForm, CorrecteurForm, EcoleForm, MembreForm, PublicationForm, generer_mot_de_passe

SECRET_SESSION_KEY = 'administration_secret'


# Ancien nom conservé : toutes les pages d'administration exigent le groupe Organisation.
staff_required = organisation_requise


def annee_courante():
    annee = _annee_active()
    return annee.annee if annee else timezone.localdate().year


def _memoriser_secret(request, titre, identifiant, mot_de_passe):
    """Garde un identifiant/mot de passe en session pour l'afficher UNE fois.

    La session est stockée côté serveur, contrairement aux messages Django
    (cookie) : le mot de passe ne transite pas dans un cookie.
    """
    request.session[SECRET_SESSION_KEY] = {
        'titre': titre, 'identifiant': identifiant, 'mot_de_passe': mot_de_passe,
    }


def _lire_secret(request):
    return request.session.pop(SECRET_SESSION_KEY, None)


def _page(request, queryset, par_page=25):
    return Paginator(queryset, par_page).get_page(request.GET.get('page'))


# ---------------------------------------------------------------- Tableau de bord

@staff_required
def dashboard(request):
    annee = annee_courante()
    eleves = Eleve.objects.filter(annee_participation=annee)
    par_statut = {r['statut_validation']: r['n'] for r in eleves.order_by().values('statut_validation').annotate(n=Count('id'))}
    par_classe = {r['classe']: r['n'] for r in eleves.exclude(statut_validation='rejete').order_by().values('classe').annotate(n=Count('id'))}
    valides = par_statut.get('valide', 0)
    notes_saisies = Note.objects.filter(annee=annee).count()

    correcteurs = (
        Correcteur.objects.select_related('user')
        .annotate(
            nb_assignes=Count('assignations', filter=Q(assignations__annee=annee), distinct=True),
            nb_notes=Count('notes', filter=Q(notes__annee=annee), distinct=True),
        )
        .order_by('nom', 'prenom')
    )

    context = {
        'annee': annee,
        'nb_lycees': Ecole.objects.filter(participations__annee=annee, statut='actif').count(),
        'nb_candidats': sum(par_statut.values()),
        'nb_en_attente': par_statut.get('en_attente', 0),
        'nb_valides': valides,
        'nb_rejetes': par_statut.get('rejete', 0),
        'nb_premiere': par_classe.get('Première', 0),
        'nb_terminale': par_classe.get('Terminale', 0),
        'notes_saisies': notes_saisies,
        'progression_correction': round(100 * notes_saisies / valides) if valides else 0,
        'nb_non_assignes': max(valides - AssignationCorrecteur.objects.filter(annee=annee).values('eleve').distinct().count(), 0),
        'a_valider': eleves.filter(statut_validation='en_attente').select_related('ecole').order_by('date_inscription')[:8],
        'correcteurs': correcteurs,
        'publications': Publication.objects.all()[:5],
        'lycees_sans_eleve': Ecole.objects.filter(participations__annee=annee, statut='actif')
                                          .annotate(n=Count('eleves', filter=Q(eleves__annee_participation=annee)))
                                          .filter(n=0).count(),
    }
    return render(request, 'administration/dashboard.html', context)


# ---------------------------------------------------------------- Lycées

@staff_required
def ecoles(request):
    q = request.GET.get('q', '').strip()
    statut = request.GET.get('statut', '')
    annee = request.GET.get('annee', '')
    qs = Ecole.objects.annotate(
        nb_eleves=Count('eleves', distinct=True),
        nb_valides=Count('eleves', filter=Q(eleves__statut_validation='valide'), distinct=True),
    ).order_by('nom')
    if q:
        qs = qs.filter(Q(nom__icontains=q) | Q(region__icontains=q) | Q(commune__icontains=q)
                       | Q(code_unique__iexact=q) | Q(email__icontains=q))
    if statut in ('actif', 'desactive'):
        qs = qs.filter(statut=statut)
    if annee.isdigit():
        qs = qs.filter(participations__annee=int(annee))
    annees = Annee.objects.order_by('-annee').values_list('annee', flat=True)
    return render(request, 'administration/ecoles.html', {
        'page': _page(request, qs), 'q': q, 'statut': statut, 'annee': annee, 'annees': annees,
        'total': qs.count(),
    })


@staff_required
def ecole_create(request):
    edition = _annee_active()
    form = EcoleForm(request.POST or None, annee=edition)
    if request.method == 'POST' and form.is_valid():
        mot_de_passe = generer_mot_de_passe()
        with transaction.atomic():
            ecole = form.save()
            ecole.creer_ou_synchroniser_compte(mot_de_passe)
            if edition and form.cleaned_data.get('inscrire'):
                Participation.objects.get_or_create(ecole=ecole, annee=edition)
        _memoriser_secret(request, f"Accès de « {ecole.nom} »", ecole.code_unique, mot_de_passe)
        messages.success(request, f"Le lycée « {ecole.nom} » a été créé.")
        return redirect('administration:ecole_detail', pk=ecole.pk)
    return render(request, 'administration/form.html', {
        'form': form, 'titre': "Nouveau lycée",
        'sous_titre': "Un code d'accès et un mot de passe seront générés automatiquement.",
        'retour': 'administration:ecoles', 'section': 'Lycées',
    })


@staff_required
def ecole_detail(request, pk):
    ecole = get_object_or_404(Ecole.objects.select_related('user'), pk=pk)
    edition = _annee_active()
    eleves = ecole.eleves.all().order_by('-annee_participation_id', 'classe', 'nom')
    courants = ecole.eleves_de(edition) if edition else ecole.eleves.none()
    return render(request, 'administration/ecole_detail.html', {
        'ecole': ecole, 'eleves': eleves, 'secret': _lire_secret(request),
        'edition': edition,
        'participe': bool(edition) and ecole.participe_a(edition),
        'participations': ecole.participations.order_by('-annee_id'),
        'nb_premiere': courants.filter(classe='Première').count(),
        'nb_terminale': courants.filter(classe='Terminale').count(),
    })


@staff_required
def ecole_edit(request, pk):
    ecole = get_object_or_404(Ecole, pk=pk)
    form = EcoleForm(request.POST or None, instance=ecole)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
            ecole.creer_ou_synchroniser_compte()
        messages.success(request, "Les informations du lycée ont été mises à jour.")
        return redirect('administration:ecole_detail', pk=ecole.pk)
    return render(request, 'administration/form.html', {
        'form': form, 'titre': f"Modifier « {ecole.nom} »", 'retour_url': ecole.pk,
        'retour': 'administration:ecole_detail', 'section': 'Lycées',
    })


@staff_required
@require_POST
def ecole_toggle(request, pk):
    ecole = get_object_or_404(Ecole, pk=pk)
    ecole.statut = 'desactive' if ecole.statut == 'actif' else 'actif'
    with transaction.atomic():
        ecole.save(update_fields=['statut'])
        ecole.creer_ou_synchroniser_compte()  # compte bloqué si le lycée est désactivé
    messages.success(request, f"Le lycée est maintenant {ecole.get_statut_display().lower()}.")
    return redirect('administration:ecole_detail', pk=pk)


@staff_required
@require_POST
def ecole_reset_password(request, pk):
    ecole = get_object_or_404(Ecole, pk=pk)
    mot_de_passe = generer_mot_de_passe()
    ecole.creer_ou_synchroniser_compte(mot_de_passe)
    _memoriser_secret(request, f"Nouvel accès de « {ecole.nom} »", ecole.code_unique, mot_de_passe)
    messages.success(request, "Un nouveau mot de passe a été généré. L'ancien ne fonctionne plus.")
    return redirect('administration:ecole_detail', pk=pk)


@staff_required
@require_POST
def ecole_participation(request, pk):
    """Inscrit le lycée à l'édition active, ou l'en retire s'il n'a aucun élève."""
    ecole = get_object_or_404(Ecole, pk=pk)
    edition = _annee_active()
    if edition is None:
        messages.error(request, "Aucune édition n'est active.")
        return redirect('administration:ecole_detail', pk=pk)
    participation = ecole.participations.filter(annee=edition).first()
    if participation is None:
        Participation.objects.create(ecole=ecole, annee=edition)
        messages.success(request, f"Le lycée est inscrit à l'édition {edition.annee}.")
    elif ecole.eleves_de(edition).exists():
        messages.error(request, "Ce lycée a déjà des candidats pour cette édition : il ne peut pas en être retiré.")
    else:
        participation.delete()
        messages.success(request, f"Le lycée est retiré de l'édition {edition.annee}.")
    return redirect('administration:ecole_detail', pk=pk)


# ---------------------------------------------------------------- Candidats

@validation_requise
def eleves(request):
    annee = request.GET.get('annee') or str(annee_courante())
    q = request.GET.get('q', '').strip()
    statut = request.GET.get('statut', '')
    classe = request.GET.get('classe', '')
    serie = request.GET.get('serie', '')
    ecole = request.GET.get('ecole', '')

    qs = Eleve.objects.select_related('ecole').order_by('ecole__nom', 'classe', 'nom')
    if annee.isdigit():
        qs = qs.filter(annee_participation=int(annee))
    if q:
        qs = qs.filter(Q(nom__icontains=q) | Q(prenom__icontains=q) | Q(code_eleve__iexact=q)
                       | Q(email__icontains=q) | Q(ecole__nom__icontains=q))
    if statut in dict(Eleve.STATUT_CHOICES):
        qs = qs.filter(statut_validation=statut)
    if classe in dict(Eleve.CLASSE_CHOICES):
        qs = qs.filter(classe=classe)
    if serie in dict(Eleve.SERIE_CHOICES):
        qs = qs.filter(serie=serie)
    if ecole.isdigit():
        qs = qs.filter(ecole_id=int(ecole))

    base = Eleve.objects.filter(annee_participation=int(annee)) if annee.isdigit() else Eleve.objects.all()
    compteurs = {r['statut_validation']: r['n'] for r in base.order_by().values('statut_validation').annotate(n=Count('id'))}

    return render(request, 'administration/eleves.html', {
        'page': _page(request, qs, 30), 'total': qs.count(),
        'annee': annee, 'q': q, 'statut': statut, 'classe': classe, 'serie': serie, 'ecole': ecole,
        'compteurs': compteurs, 'nb_tous': sum(compteurs.values()),
        'ecoles': Ecole.objects.order_by('nom').only('id', 'nom'),
        'annees': Annee.objects.order_by('-annee').values_list('annee', flat=True),
        'choix_statut': Eleve.STATUT_CHOICES, 'choix_classe': Eleve.CLASSE_CHOICES, 'choix_serie': Eleve.SERIE_CHOICES,
    })


@validation_requise
@require_POST
def eleves_action(request):
    """Validation / rejet / remise en attente d'un ou plusieurs candidats."""
    action = request.POST.get('action')
    nouveaux = {'valider': 'valide', 'rejeter': 'rejete', 'attente': 'en_attente'}
    ids = [i for i in request.POST.getlist('ids') if i.isdigit()]
    retour = request.POST.get('next') or ''
    if not retour.startswith('/') or retour.startswith('//'):
        retour = None

    if action not in nouveaux or not ids:
        messages.warning(request, "Sélectionnez au moins un candidat et une action.")
        return redirect(retour or 'administration:eleves')

    statut = nouveaux[action]
    motif = (request.POST.get('motif') or '').strip()[:300] if statut == 'rejete' else ''
    with transaction.atomic():
        qs = Eleve.objects.select_for_update().filter(pk__in=ids)
        if statut == 'en_attente':
            n = qs.update(statut_validation=statut, date_validation=None, valide_par=None, motif_rejet='')
        else:
            n = qs.update(statut_validation=statut, date_validation=timezone.now(),
                          valide_par=request.user, motif_rejet=motif)

    libelle = {'valide': 'validé', 'rejete': 'rejeté', 'en_attente': 'remis en attente'}[statut]
    messages.success(request, f"{n} candidat{'s' if n > 1 else ''} {libelle}{'s' if n > 1 else ''}.")
    return redirect(retour or 'administration:eleves')


# ---------------------------------------------------------------- Correcteurs

@staff_required
def correcteurs(request):
    annee = annee_courante()
    q = request.GET.get('q', '').strip()
    qs = (
        Correcteur.objects.select_related('user')
        .annotate(
            nb_assignes=Count('assignations', filter=Q(assignations__annee=annee), distinct=True),
            nb_notes=Count('notes', filter=Q(notes__annee=annee), distinct=True),
        )
        .order_by('nom', 'prenom')
    )
    if q:
        qs = qs.filter(Q(nom__icontains=q) | Q(prenom__icontains=q) | Q(email__icontains=q)
                       | Q(specialite__icontains=q) | Q(user__username__icontains=q))
    return render(request, 'administration/correcteurs.html', {
        'correcteurs': qs, 'q': q, 'annee': annee, 'secret': _lire_secret(request),
    })


@staff_required
def correcteur_create(request):
    form = CorrecteurForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            correcteur, mot_de_passe = form.save()
        _memoriser_secret(request, f"Accès de {correcteur.nom_complet}", correcteur.user.username, mot_de_passe)
        messages.success(request, f"Le correcteur {correcteur.nom_complet} a été créé.")
        return redirect('administration:correcteurs')
    return render(request, 'administration/form.html', {
        'form': form, 'titre': "Nouveau correcteur",
        'sous_titre': "Un compte de connexion et un mot de passe provisoire seront créés.",
        'retour': 'administration:correcteurs', 'section': 'Correcteurs',
    })


@staff_required
def correcteur_edit(request, pk):
    correcteur = get_object_or_404(Correcteur.objects.select_related('user'), pk=pk)
    form = CorrecteurForm(request.POST or None, instance=correcteur)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
        messages.success(request, "Le correcteur a été mis à jour.")
        return redirect('administration:correcteurs')
    return render(request, 'administration/form.html', {
        'form': form, 'titre': f"Modifier {correcteur.nom_complet}",
        'retour': 'administration:correcteurs', 'section': 'Correcteurs',
    })


@staff_required
@require_POST
def correcteur_toggle(request, pk):
    correcteur = get_object_or_404(Correcteur.objects.select_related('user'), pk=pk)
    user = correcteur.user
    user.is_active = not user.is_active
    user.save(update_fields=['is_active'])
    etat = "réactivé" if user.is_active else "désactivé (il ne peut plus se connecter)"
    messages.success(request, f"Le compte de {correcteur.nom_complet} est {etat}.")
    return redirect('administration:correcteurs')


@staff_required
@require_POST
def correcteur_reset_password(request, pk):
    correcteur = get_object_or_404(Correcteur.objects.select_related('user'), pk=pk)
    mot_de_passe = generer_mot_de_passe()
    correcteur.user.set_password(mot_de_passe)
    correcteur.user.save(update_fields=['password'])
    _memoriser_secret(request, f"Nouvel accès de {correcteur.nom_complet}", correcteur.user.username, mot_de_passe)
    messages.success(request, "Un nouveau mot de passe provisoire a été généré.")
    return redirect('administration:correcteurs')


# ---------------------------------------------------------------- Publications

@staff_required
def publications(request):
    statut = request.GET.get('statut', '')
    qs = Publication.objects.select_related('auteur')
    if statut in dict(Publication.STATUT_CHOICES):
        qs = qs.filter(statut=statut)
    return render(request, 'administration/publications.html', {
        'page': _page(request, qs, 20), 'statut': statut, 'maintenant': timezone.now(),
    })


@staff_required
def publication_create(request):
    form = PublicationForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        publication = form.save(commit=False)
        publication.auteur = request.user
        publication.save()
        messages.success(request, "Publication enregistrée.")
        return redirect('administration:publications')
    return render(request, 'administration/publication_form.html', {'form': form, 'titre': "Nouvelle publication"})


@staff_required
def publication_edit(request, pk):
    publication = get_object_or_404(Publication, pk=pk)
    form = PublicationForm(request.POST or None, request.FILES or None, instance=publication)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Publication mise à jour.")
        return redirect('administration:publications')
    return render(request, 'administration/publication_form.html', {
        'form': form, 'titre': "Modifier la publication", 'publication': publication,
    })


@staff_required
@require_POST
def publication_delete(request, pk):
    publication = get_object_or_404(Publication, pk=pk)
    titre = publication.titre
    publication.image.delete(save=False)
    publication.piece_jointe.delete(save=False)
    publication.delete()
    messages.success(request, f"« {titre} » a été supprimée.")
    return redirect('administration:publications')


# ---------------------------------------------------------------- Éditions (années)

@staff_required
def annees(request):
    form = AnneeForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        annee = form.save()
        messages.success(request, f"Édition {annee.annee} enregistrée.")
        return redirect('administration:annees')
    liste = Annee.objects.order_by('-annee')
    comptes_eleves = dict(Eleve.objects.order_by().values_list('annee_participation').annotate(n=Count('id')))
    comptes_ecoles = dict(Participation.objects.order_by().values_list('annee').annotate(n=Count('id')))
    lignes = [(a, comptes_ecoles.get(a.annee, 0), comptes_eleves.get(a.annee, 0)) for a in liste]
    return render(request, 'administration/annees.html', {'form': form, 'lignes': lignes})


@staff_required
def annee_edit(request, pk):
    annee = get_object_or_404(Annee, pk=pk)
    form = AnneeForm(request.POST or None, instance=annee)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f"Édition {annee.annee} mise à jour.")
        return redirect('administration:annees')
    return render(request, 'administration/form.html', {
        'form': form, 'titre': f"Modifier l'édition {annee.annee}",
        'retour': 'administration:annees', 'section': 'Éditions',
    })


@staff_required
@require_POST
def annee_activer(request, pk):
    annee = get_object_or_404(Annee, pk=pk)
    annee.active = True
    annee.save()  # Annee.save() désactive les autres éditions
    messages.success(request, f"L'édition {annee.annee} est maintenant l'édition active.")
    return redirect('administration:annees')


@staff_required
@require_POST
def annee_reconduire(request, pk):
    """Inscrit à cette édition tous les lycées actifs qui n'y sont pas encore."""
    annee = get_object_or_404(Annee, pk=pk)
    deja = set(annee.participations.values_list('ecole_id', flat=True))
    nouvelles = [Participation(ecole=e, annee=annee)
                 for e in Ecole.objects.filter(statut='actif').exclude(pk__in=deja)]
    Participation.objects.bulk_create(nouvelles)
    messages.success(request, f"{len(nouvelles)} lycée{'s' if len(nouvelles) > 1 else ''} inscrit"
                              f"{'s' if len(nouvelles) > 1 else ''} à l'édition {annee.annee}.")
    return redirect('administration:annees')


# ---------------------------------------------------------------- Équipe

def _membres():
    noms = [nom for nom, _ in GROUPES_EQUIPE]
    return (User.objects.filter(Q(groups__name__in=noms) | Q(is_superuser=True))
            .prefetch_related('groups').distinct().order_by('last_name', 'first_name', 'username'))


@staff_required
def equipe(request):
    return render(request, 'administration/equipe.html', {
        'membres': _membres(), 'secret': _lire_secret(request),
    })


@staff_required
def membre_create(request):
    form = MembreForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            user, mot_de_passe = form.save()
        _memoriser_secret(request, f"Accès de {user.get_full_name()}", user.username, mot_de_passe)
        messages.success(request, f"{user.get_full_name()} a rejoint l'équipe.")
        return redirect('administration:equipe')
    return render(request, 'administration/form.html', {
        'form': form, 'titre': "Nouveau membre de l'équipe",
        'sous_titre': "Un mot de passe provisoire sera généré. Le membre pourra le changer ensuite.",
        'retour': 'administration:equipe', 'section': 'Équipe',
    })


def _membre_modifiable(request, user):
    if user == request.user:
        messages.error(request, "Vous ne pouvez pas modifier votre propre rôle ni désactiver votre propre compte.")
        return False
    if user.is_superuser and not request.user.is_superuser:
        messages.error(request, "Seul un superutilisateur peut modifier ce compte.")
        return False
    return True


@staff_required
def membre_edit(request, pk):
    user = get_object_or_404(_membres(), pk=pk)
    if not _membre_modifiable(request, user):
        return redirect('administration:equipe')
    form = MembreForm(request.POST or None, instance=user)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
        messages.success(request, "Le membre a été mis à jour.")
        return redirect('administration:equipe')
    return render(request, 'administration/form.html', {
        'form': form, 'titre': f"Modifier {user.get_full_name() or user.username}",
        'retour': 'administration:equipe', 'section': 'Équipe',
    })


@staff_required
@require_POST
def membre_toggle(request, pk):
    user = get_object_or_404(_membres(), pk=pk)
    if _membre_modifiable(request, user):
        user.is_active = not user.is_active
        user.save(update_fields=['is_active'])
        messages.success(request, f"Le compte de {user.get_full_name() or user.username} est "
                                  f"{'réactivé' if user.is_active else 'désactivé'}.")
    return redirect('administration:equipe')


@staff_required
@require_POST
def membre_reset_password(request, pk):
    user = get_object_or_404(_membres(), pk=pk)
    if _membre_modifiable(request, user):
        mot_de_passe = generer_mot_de_passe()
        user.set_password(mot_de_passe)
        user.save(update_fields=['password'])
        _memoriser_secret(request, f"Nouvel accès de {user.get_full_name() or user.username}",
                          user.username, mot_de_passe)
        messages.success(request, "Un nouveau mot de passe provisoire a été généré.")
    return redirect('administration:equipe')
