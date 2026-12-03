import secrets

from django import forms
from django.contrib.auth.models import Group, User
from django.utils import timezone

from accounts.models import Correcteur
from accounts.roles import CORRECTEUR, GROUPES_EQUIPE, ORGANISATION, VALIDATEUR
from grading.models import Annee
from publications.models import Publication
from schools.models import Ecole

ALPHABET_LISIBLE = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789'


def generer_mot_de_passe(longueur=12):
    """Mot de passe aléatoire sans caractères ambigus (0/O, 1/l/I)."""
    return ''.join(secrets.choice(ALPHABET_LISIBLE) for _ in range(longueur))


class DateInput(forms.DateInput):
    input_type = 'date'

    def __init__(self, **kwargs):
        super().__init__(format='%Y-%m-%d', **kwargs)


class DateTimeInput(forms.DateTimeInput):
    input_type = 'datetime-local'

    def __init__(self, **kwargs):
        super().__init__(format='%Y-%m-%dT%H:%M', **kwargs)


class EcoleForm(forms.ModelForm):
    inscrire = forms.BooleanField(
        required=False, initial=True, label="Inscrire ce lycée à l'édition en cours",
        help_text="Le lycée ne peut présenter des élèves que pour les éditions auxquelles il est inscrit.",
    )

    class Meta:
        model = Ecole
        fields = ['nom', 'region', 'departement', 'commune', 'email', 'telephone', 'statut']
        help_texts = {'email': "Le lien « Mot de passe oublié » du lycée est envoyé à cette adresse."}

    def __init__(self, *args, annee=None, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields.pop('inscrire')
        else:
            self.fields.pop('statut')
            if annee is None:
                self.fields.pop('inscrire')
            else:
                self.fields['inscrire'].label = f"Inscrire ce lycée à l'édition {annee.annee}"


class CorrecteurForm(forms.ModelForm):
    username = forms.CharField(
        label="Identifiant de connexion", max_length=150,
        help_text="Utilisé pour se connecter, ex. : a.ndiaye",
    )

    class Meta:
        model = Correcteur
        fields = ['prenom', 'nom', 'email', 'telephone', 'specialite']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['username'].initial = self.instance.user.username
        self.order_fields(['prenom', 'nom', 'username', 'email', 'telephone', 'specialite'])

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        qs = User.objects.filter(username__iexact=username)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.user_id)
        if qs.exists():
            raise forms.ValidationError("Cet identifiant est déjà utilisé.")
        return username

    def save(self, commit=True):
        """Crée ou met à jour le compte utilisateur lié. Renvoie (correcteur, mot_de_passe|None)."""
        correcteur = super().save(commit=False)
        mot_de_passe = None
        if correcteur.pk:
            user = correcteur.user
        else:
            user = User(is_active=True)
            mot_de_passe = generer_mot_de_passe()
            user.set_password(mot_de_passe)
        user.username = self.cleaned_data['username']
        user.first_name = correcteur.prenom
        user.last_name = correcteur.nom
        user.email = correcteur.email
        user.save()
        user.groups.add(Group.objects.get_or_create(name=CORRECTEUR)[0])
        correcteur.user = user
        correcteur.save()
        return correcteur, mot_de_passe


class MembreForm(forms.ModelForm):
    """Membre de l'équipe d'organisation (Organisation ou Validateur)."""

    role = forms.ChoiceField(label="Rôle", choices=GROUPES_EQUIPE, widget=forms.RadioSelect)

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'username', 'email']
        labels = {'first_name': "Prénom", 'last_name': "Nom", 'username': "Identifiant de connexion",
                  'email': "E-mail"}
        help_texts = {'username': "Ex. : a.diagne", 'email': "Sert à la réinitialisation du mot de passe."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for champ in ('first_name', 'last_name', 'email'):
            self.fields[champ].required = True
        if self.instance.pk:
            groupes = set(self.instance.groups.values_list('name', flat=True))
            self.fields['role'].initial = ORGANISATION if ORGANISATION in groupes else VALIDATEUR

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        qs = User.objects.filter(username__iexact=username).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Cet identifiant est déjà utilisé.")
        return username

    def save(self, commit=True):
        """Renvoie (utilisateur, mot_de_passe provisoire | None)."""
        user = super().save(commit=False)
        mot_de_passe = None
        if not user.pk:
            mot_de_passe = generer_mot_de_passe()
            user.set_password(mot_de_passe)
        user.save()
        groupes = {nom: Group.objects.get_or_create(name=nom)[0] for nom, _ in GROUPES_EQUIPE}
        user.groups.remove(*groupes.values())
        user.groups.add(groupes[self.cleaned_data['role']])
        return user, mot_de_passe


class PublicationForm(forms.ModelForm):
    class Meta:
        model = Publication
        fields = ['titre', 'categorie', 'resume', 'contenu', 'image', 'piece_jointe',
                  'date_limite', 'statut', 'date_publication', 'epingle']
        widgets = {
            'resume': forms.Textarea(attrs={'rows': 2}),
            'contenu': forms.Textarea(attrs={'rows': 14}),
            'date_limite': DateInput(),
            'date_publication': DateTimeInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['date_publication'].input_formats = ['%Y-%m-%dT%H:%M']
        if not self.instance.pk:
            self.initial.setdefault('date_publication', timezone.localtime().replace(second=0, microsecond=0))


class AnneeForm(forms.ModelForm):
    class Meta:
        model = Annee
        fields = ['annee', 'date_debut', 'date_fin', 'quota_par_niveau', 'active']
        widgets = {'date_debut': DateInput(), 'date_fin': DateInput()}

    def clean(self):
        donnees = super().clean()
        debut, fin = donnees.get('date_debut'), donnees.get('date_fin')
        if debut and fin and fin < debut:
            self.add_error('date_fin', "La date de fin doit être postérieure à la date de début.")
        return donnees
