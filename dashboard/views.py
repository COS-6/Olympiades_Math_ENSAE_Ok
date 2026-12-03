from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.db.models import Count, Avg, Q, Max
from schools.models import Ecole
from students.models import Eleve
from grading.models import Note, Annee
from datetime import datetime
from django.contrib import messages

from accounts.roles import est_correcteur, est_organisation, espace_accueil, peut_valider


def get_annee_active():
    """Récupère l'année active ou l'année courante par défaut"""
    try:
        annee_obj = Annee.objects.get(active=True)
        return annee_obj.annee
    except Annee.DoesNotExist:
        return datetime.now().year


@login_required
def home(request):
    """Point d'entrée après connexion : chaque rôle est envoyé vers son espace."""
    destination = espace_accueil(request.user)
    if destination != 'dashboard:home':
        return redirect(destination)
    # Compte sans rôle (ex. ancien compte) : page d'information.
    return render(request, 'dashboard/home.html', {'current_year': get_annee_active()})


@login_required
def stats_dashboard(request):
    """Statistiques et classements.

    Organisation et validateurs voient les noms ; les correcteurs ne voient
    que les codes des copies (correction anonyme).
    """
    if not (peut_valider(request.user) or est_correcteur(request.user)):
        messages.error(request, "Vous n'avez pas accès aux statistiques.")
        return redirect('dashboard:home')

    annee_active = get_annee_active()
    try:
        year = int(request.GET.get('year', annee_active))
    except ValueError:
        year = annee_active

    # Statistiques générales
    total_lycees = Ecole.objects.filter(participations__annee=year, statut='actif').count()
    total_candidats = Eleve.objects.filter(annee_participation=year).count()

    # Répartition par niveau
    premiere = Eleve.objects.filter(annee_participation=year, classe='Première').count()
    terminale = Eleve.objects.filter(annee_participation=year, classe='Terminale').count()

    # Répartition par série
    s1 = Eleve.objects.filter(annee_participation=year, serie='S1').count()
    s2 = Eleve.objects.filter(annee_participation=year, serie='S2').count()

    # Répartition par statut
    en_attente = Eleve.objects.filter(annee_participation=year, statut_validation='en_attente').count()
    valides = Eleve.objects.filter(annee_participation=year, statut_validation='valide').count()
    rejetes = Eleve.objects.filter(annee_participation=year, statut_validation='rejete').count()

    # Top 5 des meilleurs candidats par niveau
    top_premiere = Note.objects.filter(
        classe='Première',
        annee=year
    ).select_related('eleve').order_by('-note')[:5]

    top_terminale = Note.objects.filter(
        classe='Terminale',
        annee=year
    ).select_related('eleve').order_by('-note')[:5]

    # Statistiques des notes avec meilleure note
    notes_stats = Note.objects.filter(annee=year).aggregate(
        moyenne=Avg('note'),
        total=Count('id'),
        max_note=Max('note')
    )

    # Récupérer l'élève avec la meilleure note
    meilleur_eleve = Note.objects.filter(annee=year).select_related('eleve').order_by('-note').first()

    # Répartition par région
    regions = Ecole.objects.filter(participations__annee=year).values('region').annotate(
        count=Count('id')
    ).order_by('-count')

    # Calcul des pourcentages pour l'affichage
    total_eleves = premiere + terminale
    premiere_pourcentage = (premiere / total_eleves * 100) if total_eleves > 0 else 0
    terminale_pourcentage = (terminale / total_eleves * 100) if total_eleves > 0 else 0

    total_series = s1 + s2
    s1_pourcentage = (s1 / total_series * 100) if total_series > 0 else 0
    s2_pourcentage = (s2 / total_series * 100) if total_series > 0 else 0

    # Liste des années disponibles
    annees_disponibles = Annee.objects.all().order_by('-annee')

    context = {
        'year': year,
        'annee_active': annee_active,
        'annees_disponibles': annees_disponibles,
        'total_lycees': total_lycees,
        'total_candidats': total_candidats,
        'premiere': premiere,
        'terminale': terminale,
        's1': s1,
        's2': s2,
        'en_attente': en_attente,
        'valides': valides,
        'rejetes': rejetes,
        'top_premiere': top_premiere,
        'top_terminale': top_terminale,
        'notes_stats': notes_stats,
        'meilleur_eleve': meilleur_eleve,
        'regions': regions,
        'premiere_pourcentage': premiere_pourcentage,
        'terminale_pourcentage': terminale_pourcentage,
        's1_pourcentage': s1_pourcentage,
        's2_pourcentage': s2_pourcentage,
        'anonyme': not peut_valider(request.user),
        'peut_exporter': est_organisation(request.user),
    }

    return render(request, 'dashboard/stats.html', context)


@login_required
def export_pdf(request):
    """Exporte les statistiques en PDF"""
    if not est_organisation(request.user):
        messages.error(request, "Vous n'avez pas la permission d'exporter des rapports.")
        return redirect('dashboard:home')

    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        from io import BytesIO

        annee_active = get_annee_active()
        year = int(request.GET.get('year', annee_active))

        buffer = BytesIO()
        p = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4

        # En-tête
        p.setFont("Helvetica-Bold", 16)
        p.drawString(100, 800, f"Rapport Olympiades Mathématiques ENSAE - {year}")

        # Date
        p.setFont("Helvetica", 12)
        p.drawString(100, 770, f"Date: {datetime.now().strftime('%d/%m/%Y')}")

        # Statistiques
        y = 730

        stats = {
            'Lycées participants': Ecole.objects.filter(statut='actif', participations__annee=year).count(),
            'Candidats inscrits': Eleve.objects.filter(annee_participation=year).count(),
            'Candidats validés': Eleve.objects.filter(annee_participation=year, statut_validation='valide').count(),
            'Élèves Première': Eleve.objects.filter(annee_participation=year, classe='Première').count(),
            'Élèves Terminale': Eleve.objects.filter(annee_participation=year, classe='Terminale').count(),
            'Série S1': Eleve.objects.filter(annee_participation=year, serie='S1').count(),
            'Série S2': Eleve.objects.filter(annee_participation=year, serie='S2').count(),
        }

        p.setFont("Helvetica", 12)
        for label, value in stats.items():
            p.drawString(100, y, f"{label}: {value}")
            y -= 30
            if y < 100:
                p.showPage()
                y = 750
                p.setFont("Helvetica", 12)

        p.showPage()
        p.save()

        buffer.seek(0)
        response = HttpResponse(buffer, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="rapport_olympiades_{year}.pdf"'

        return response

    except ImportError:
        messages.error(request, "La génération PDF n'est pas disponible.")
        return redirect('dashboard:stats')
    except Exception as e:
        messages.error(request, f"Erreur lors de la génération du PDF: {str(e)}")
        return redirect('dashboard:stats')


@login_required
def export_excel(request):
    """Exporte les données en Excel"""
    if not est_organisation(request.user):
        messages.error(request, "Vous n'avez pas la permission d'exporter des rapports.")
        return redirect('dashboard:home')

    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment
    from io import BytesIO

    annee_active = get_annee_active()
    year = int(request.GET.get('year', annee_active))

    wb = Workbook()
    ws = wb.active
    ws.title = f"Olympiades {year}"

    # En-têtes
    headers = ['Code', 'Nom', 'Prénom', 'Classe', 'Série', 'École', 'Statut', 'Note']
    ws.append(headers)

    # Style des en-têtes
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')

    # Données des élèves
    eleves = Eleve.objects.filter(annee_participation=year).select_related('ecole')
    notes = dict(Note.objects.filter(annee=year).values_list('eleve_id', 'note'))
    for eleve in eleves:
        note_value = notes.get(eleve.pk, "")
        
        ws.append([
            eleve.code_eleve,
            eleve.nom,
            eleve.prenom,
            eleve.classe,
            eleve.serie,
            eleve.ecole.nom,
            eleve.get_statut_validation_display() if hasattr(eleve, 'get_statut_validation_display') else eleve.statut_validation,
            note_value
        ])

    # Ajuster la largeur des colonnes
    for column in ws.columns:
        max_length = 0
        column_cells = [cell for cell in column]
        for cell in column_cells:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = (max_length + 2)
        ws.column_dimensions[column_cells[0].column_letter].width = adjusted_width

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="olympiades_{year}.xlsx"'

    return response