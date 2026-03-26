from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

# --- INFRASTRUCTURE ---
class Campus(models.Model):
    nom = models.CharField(max_length=100)
    adresse = models.CharField(max_length=200, blank=True)
    def __str__(self): return self.nom

class Salle(models.Model):
    nom = models.CharField(max_length=50)
    capacite = models.IntegerField(default=30)
    campus = models.ForeignKey(Campus, on_delete=models.CASCADE)
    def __str__(self): return f"{self.nom} ({self.campus.nom})"

# --- ACADÉMIQUE ---
class Departement(models.Model):
    nom = models.CharField(max_length=100)
    def __str__(self): return self.nom

class Filiere(models.Model):
    nom = models.CharField(max_length=100)
    departement = models.ForeignKey(Departement, on_delete=models.CASCADE)
    def __str__(self): return self.nom

class Niveau(models.Model):
    libelle = models.CharField(max_length=50, unique=True)
    description = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return self.libelle

class Classe(models.Model):
    libelle = models.CharField(max_length=100)
    filiere = models.ForeignKey(Filiere, on_delete=models.CASCADE)
    niveau = models.ForeignKey(Niveau, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"{self.libelle} ({self.niveau.libelle if self.niveau else 'Niveau non défini'})"

# --- PROFILS (Lien avec User de Django) ---
class Etudiant(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    classe = models.ForeignKey(Classe, on_delete=models.CASCADE)
    matricule = models.CharField(max_length=20, unique=True)
    def __str__(self): return f"{self.user.last_name} {self.user.first_name}"

class Enseignant(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    specialite = models.CharField(max_length=100)
    def __str__(self): return f"M. {self.user.last_name}"

# --- COEURS DU SYSTÈME ---
class Cours(models.Model):
    libelle = models.CharField(max_length=100)
    code_ue = models.CharField(max_length=20, unique=True, null=True)
    def __str__(self): return self.libelle

class Seance(models.Model):
    JOURS = [('LUN', 'Lundi'), ('MAR', 'Mardi'), ('MER', 'Mercredi'), ('JEU', 'Jeudi'), ('VEN', 'Vendredi'), ('SAM', 'Samedi')]
    jour = models.CharField(max_length=3, choices=JOURS)
    heure_debut = models.TimeField()
    heure_fin = models.TimeField()
    cours = models.ForeignKey(Cours, on_delete=models.CASCADE)
    enseignant = models.ForeignKey(Enseignant, on_delete=models.CASCADE)
    classe = models.ForeignKey(Classe, on_delete=models.CASCADE)
    salle = models.ForeignKey(Salle, on_delete=models.CASCADE)

    def clean(self):
        # Empêcher qu'un prof soit à deux endroits à la fois
        conflit_prof = Seance.objects.filter(
            jour=self.jour, enseignant=self.enseignant,
            heure_debut__lt=self.heure_fin, heure_fin__gt=self.heure_debut
        ).exclude(pk=self.pk)
        if conflit_prof.exists():
            raise ValidationError("Cet enseignant a déjà un cours sur ce créneau.")

        # Empêcher que deux classes soient dans la même salle
        conflit_salle = Seance.objects.filter(
            jour=self.jour, salle=self.salle,
            heure_debut__lt=self.heure_fin, heure_fin__gt=self.heure_debut
        ).exclude(pk=self.pk)
        if conflit_salle.exists():
            raise ValidationError("Cette salle est déjà occupée sur ce créneau.")


class Disponibilite(models.Model):
    JOURS = Seance.JOURS
    STATUTS = [
        ('ATTENTE', 'En attente'),
        ('VALIDE', 'Validée'),
        ('REJETE', 'Rejetée'),
    ]

    enseignant = models.ForeignKey(Enseignant, on_delete=models.CASCADE, related_name='disponibilites')
    cours = models.ForeignKey(Cours, on_delete=models.CASCADE, null=True, blank=True)
    jour = models.CharField(max_length=3, choices=JOURS)
    heure_debut = models.TimeField()
    heure_fin = models.TimeField()
    statut = models.CharField(max_length=10, choices=STATUTS, default='ATTENTE')

    class Meta:
        ordering = ['jour', 'heure_debut']
        unique_together = ('enseignant', 'jour', 'heure_debut', 'heure_fin', 'cours')

    def clean(self):
        if self.heure_fin <= self.heure_debut:
            raise ValidationError("L'heure de fin doit être après l'heure de début.")

        if not self.enseignant_id:
            return

        # Existe déjà un créneau validé pour la même UE sur le même horaire
        conflit = Disponibilite.objects.filter(
            jour=self.jour,
            heure_debut__lt=self.heure_fin,
            heure_fin__gt=self.heure_debut,
            cours=self.cours,
            statut='VALIDE'
        ).exclude(pk=self.pk)

        if conflit.exists():
            raise ValidationError("Ce créneau est déjà occupé pour cette UE (validé).")

        # Contrôle pour l'enseignant lui-même
        conflit_personnel = Disponibilite.objects.filter(
            enseignant=self.enseignant,
            jour=self.jour,
            heure_debut__lt=self.heure_fin,
            heure_fin__gt=self.heure_debut,
            statut='VALIDE'
        ).exclude(pk=self.pk)

        if conflit_personnel.exists():
            raise ValidationError("Vous avez déjà une disponibilité validée à ce créneau.")

    def __str__(self):
        cours_lib = self.cours.libelle if self.cours else 'Sans UE'
        return f"{self.enseignant.user.last_name} {cours_lib} {self.jour} {self.heure_debut}-{self.heure_fin}"


class Note(models.Model):
    TYPE_NOTE = [('CC', 'Contrôle Continu'), ('SN', 'Session Normale'), ('EX', 'Examen')]
    etudiant = models.ForeignKey(Etudiant, on_delete=models.CASCADE)
    cours = models.ForeignKey(Cours, on_delete=models.CASCADE)
    type_note = models.CharField(max_length=3, choices=TYPE_NOTE, default='CC')
    valeur = models.FloatField()
    date_saisie = models.DateTimeField(auto_now_add=True)
    etudiant = models.ForeignKey(Etudiant, on_delete=models.CASCADE)
    cours = models.ForeignKey(Cours, on_delete=models.CASCADE)
    valeur = models.FloatField()
    date_saisie = models.DateTimeField(auto_now_add=True)

class Requete(models.Model):
    STATUTS = [('ATTENTE', 'En attente'), ('TRAITE', 'Traité'), ('REJETE', 'Rejeté')]
    etudiant = models.ForeignKey(Etudiant, on_delete=models.CASCADE)
    objet = models.CharField(max_length=200)
    message = models.TextField()
    fichier = models.FileField(upload_to='requetes/', null=True, blank=True)
    statut = models.CharField(max_length=10, choices=STATUTS, default='ATTENTE')
    date_envoi = models.DateTimeField(auto_now_add=True)