from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import HttpResponse
from django.db.models import Count, Avg, Q
from schools.models import Ecole
from students.models import Eleve
from grading.models import Note
from datetime import datetime

@login_required
def home(request):
    """Page d'accueil du dashboard"""
    context = {
        'user': request.user,
        'current_year': datetime.now().year,
    }
    
    # Si l'utilisateur est staff, afficher les statistiques globales
    if request.user.is_staff:
        context.update({
            'total_schools': Ecole.objects.filter(statut='actif').count(),
            'total_students': Eleve.objects.count(),
            'pending_students': Eleve.objects.filter(statut_validation='en_attente').count(),
            'validated_students': Eleve.objects.filter(statut_validation='valide').count(),
        })
    
    return render(request, 'dashboard/home.html', context)

@login_required
def stats_dashboard(request):
    """Dashboard avec statistiques détaillées"""
    year = request.GET.get('year', datetime.now().year)
    
    # Statistiques générales
    total_lycees = Ecole.objects.filter(annee_participation=year, statut='actif').count()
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
    
    # Statistiques des notes
    notes_stats = Note.objects.filter(annee=year).aggregate(
        moyenne=Avg('note'),
        total=Count('id')
    )
    
    # Répartition par région
    regions = Ecole.objects.filter(annee_participation=year).values('region').annotate(
        count=Count('id')
    ).order_by('-count')
    
    context = {
        'year': year,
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
        'regions': regions,
    }
    
    return render(request, 'dashboard/stats.html', context)

@login_required
@user_passes_test(lambda u: u.is_staff)
def export_pdf(request):
    """Exporte les statistiques en PDF"""
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from io import BytesIO
    
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    
    # Titre
    p.setFont("Helvetica-Bold", 16)
    p.drawString(100, 800, "Rapport Olympiades Mathématiques ENSAE")
    
    # Date
    p.setFont("Helvetica", 12)
    p.drawString(100, 770, f"Date: {datetime.now().strftime('%d/%m/%Y')}")
    
    # Statistiques
    y = 730
    year = datetime.now().year
    stats = {
        'Lycées participants': Ecole.objects.filter(annee_participation=year, statut='actif').count(),
        'Candidats inscrits': Eleve.objects.filter(annee_participation=year).count(),
        'Élèves Première': Eleve.objects.filter(annee_participation=year, classe='Première').count(),
        'Élèves Terminale': Eleve.objects.filter(annee_participation=year, classe='Terminale').count(),
        'Série S1': Eleve.objects.filter(annee_participation=year, serie='S1').count(),
        'Série S2': Eleve.objects.filter(annee_participation=year, serie='S2').count(),
    }
    
    for label, value in stats.items():
        p.drawString(100, y, f"{label}: {value}")
        y -= 30
    
    p.showPage()
    p.save()
    
    buffer.seek(0)
    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="rapport_olympiades_{year}.pdf"'
    
    return response

@login_required
@user_passes_test(lambda u: u.is_staff)
def export_excel(request):
    """Exporte les données en Excel"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment
    
    year = request.GET.get('year', datetime.now().year)
    
    wb = Workbook()
    ws = wb.active
    ws.title = f"Olympiades {year}"
    
    # En-têtes
    headers = ['Code', 'Nom', 'Prénom', 'Classe', 'Série', 'École', 'Statut']
    ws.append(headers)
    
    # Style des en-têtes
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    # Données des élèves
    eleves = Eleve.objects.filter(annee_participation=year).select_related('ecole')
    for eleve in eleves:
        ws.append([
            eleve.code_eleve,
            eleve.nom,
            eleve.prenom,
            eleve.classe,
            eleve.serie,
            eleve.ecole.nom,
            eleve.get_statut_validation_display()
        ])
    
    # Ajuster la largeur des colonnes
    for column in ws.columns:
        max_length = 0
        column = [cell for cell in column]
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(cell.value)
            except:
                pass
        adjusted_width = (max_length + 2)
        ws.column_dimensions[column[0].column_letter].width = adjusted_width
    
    # Sauvegarder dans un buffer
    from io import BytesIO
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    response = HttpResponse(
        buffer,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="olympiades_{year}.xlsx"'
    
    return response
