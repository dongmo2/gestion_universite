from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import Etudiant, Enseignant, Classe, Note, Requete, Cours, Disponibilite

# --- FORMULAIRE INSCRIPTION ÉTUDIANT ---
class EtudiantInscriptionForm(UserCreationForm):
    matricule = forms.CharField(max_length=20, required=True, label="Matricule")
    classe = forms.ModelChoiceField(queryset=Classe.objects.all(), required=True, label="Classe/Niveau")
    email = forms.EmailField(required=True)
    nom = forms.CharField(max_length=100, required=True)
    prenom = forms.CharField(max_length=100, required=True)

    class Meta(UserCreationForm.Meta):
        fields = UserCreationForm.Meta.fields + ('nom', 'prenom', 'email')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data['prenom']
        user.last_name = self.cleaned_data['nom']
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user

# --- FORMULAIRE CRÉATION ENSEIGNANT (Par l'Admin) ---
class EnseignantForm(forms.ModelForm):
    username = forms.CharField(max_length=150, label="Nom d'utilisateur")
    password = forms.CharField(widget=forms.PasswordInput, label="Mot de passe")
    nom = forms.CharField(max_length=100)
    prenom = forms.CharField(max_length=100)
    email = forms.EmailField()
    specialite = forms.CharField(max_length=100)

    class Meta:
        model = Enseignant
        fields = ['specialite']

# --- FORMULAIRE SAISIE DE NOTE (Par l'Enseignant) ---
class NoteForm(forms.ModelForm):
    class Meta:
        model = Note
        fields = ['etudiant', 'cours', 'type_note', 'valeur']
        widgets = {
            'valeur': forms.NumberInput(attrs={'step': '0.25', 'min': '0', 'max': '20'}),
        }

# --- FORMULAIRE REQUÊTE (Par l'Étudiant) ---
class RequeteForm(forms.ModelForm):
    class Meta:
        model = Requete
        fields = ['objet', 'message', 'fichier']


class DisponibiliteForm(forms.ModelForm):
    class Meta:
        model = Disponibilite
        fields = ['cours', 'jour', 'heure_debut', 'heure_fin']
        widgets = {
            'cours': forms.Select(attrs={'class': 'form-select'}),
            'jour': forms.Select(attrs={'class': 'form-select'}),
            'heure_debut': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'heure_fin': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
        }
