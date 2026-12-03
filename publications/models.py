from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

TAILLE_MAX_FICHIER = 10 * 1024 * 1024  # 10 Mo


def valider_taille(fichier):
    if fichier and fichier.size > TAILLE_MAX_FICHIER:
        raise ValidationError("Le fichier dépasse la taille maximale de 10 Mo.")


class PublicationQuerySet(models.QuerySet):
    def visibles(self):
        """Publications publiées dont la date de publication est passée."""
        return self.filter(statut=Publication.PUBLIE, date_publication__lte=timezone.now())


class Publication(models.Model):
    """Actualité, avis de concours, résultats… affichés sur le site public."""

    AVIS_CONCOURS = 'avis_concours'
    CATEGORIE_CHOICES = [
        (AVIS_CONCOURS, 'Avis de concours'),
        ('resultats', 'Résultats'),
        ('actualite', 'Actualité'),
        ('communique', 'Communiqué'),
        ('document', 'Document'),
    ]
    BROUILLON, PUBLIE = 'brouillon', 'publie'
    STATUT_CHOICES = [(BROUILLON, 'Brouillon'), (PUBLIE, 'Publié')]

    titre = models.CharField("Titre", max_length=200)
    slug = models.SlugField(max_length=220, unique=True, editable=False)
    categorie = models.CharField("Catégorie", max_length=20, choices=CATEGORIE_CHOICES, default='actualite')
    resume = models.CharField(
        "Résumé", max_length=300,
        help_text="Une ou deux phrases affichées dans la liste des publications.",
    )
    contenu = models.TextField(
        "Contenu",
        help_text="Texte de la publication. Laissez une ligne vide entre deux paragraphes.",
    )
    image = models.ImageField(
        "Image de couverture", upload_to='publications/images/', blank=True,
        validators=[valider_taille],
    )
    piece_jointe = models.FileField(
        "Pièce jointe", upload_to='publications/fichiers/', blank=True,
        validators=[
            FileExtensionValidator(['pdf', 'doc', 'docx', 'xls', 'xlsx']),
            valider_taille,
        ],
        help_text="PDF, Word ou Excel, 10 Mo maximum (ex. : règlement, liste des admis).",
    )
    date_limite = models.DateField(
        "Date limite", null=True, blank=True,
        help_text="Pour un avis de concours : date limite d'inscription.",
    )
    statut = models.CharField("Statut", max_length=12, choices=STATUT_CHOICES, default=BROUILLON)
    epingle = models.BooleanField("Épinglée en tête", default=False)
    date_publication = models.DateTimeField(
        "Date de publication", default=timezone.now,
        help_text="Une date future programme la publication.",
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='publications', verbose_name="Auteur",
    )
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    objects = PublicationQuerySet.as_manager()

    class Meta:
        verbose_name = "Publication"
        verbose_name_plural = "Publications"
        ordering = ['-epingle', '-date_publication']
        indexes = [models.Index(fields=['statut', 'date_publication'])]

    def __str__(self):
        return self.titre

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.titre)[:200] or 'publication'
            slug, n = base, 2
            while Publication.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f'{base}-{n}', n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('publications:detail', args=[self.slug])

    @property
    def est_visible(self):
        return self.statut == self.PUBLIE and self.date_publication <= timezone.now()

    @property
    def est_programmee(self):
        return self.statut == self.PUBLIE and self.date_publication > timezone.now()

    @property
    def inscriptions_ouvertes(self):
        return bool(self.date_limite and self.date_limite >= timezone.localdate())

    @property
    def extension_piece_jointe(self):
        if not self.piece_jointe:
            return ''
        return self.piece_jointe.name.rsplit('.', 1)[-1].upper()
