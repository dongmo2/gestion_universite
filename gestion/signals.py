from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Etudiant, Enseignant
from django.contrib.auth import authenticate
from django.core.mail.backends.console import EmailBackend

EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = 'no-reply@universite.local'
LOGIN_REDIRECT_URL = 'dashboard_redirect'
LOGOUT_REDIRECT_URL = 'login'

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """
    Ce signal s'active chaque fois qu'un User est créé.
    Il vérifie si l'utilisateur est un superuser (Admin). 
    Si ce n'est pas le cas, on peut lui assigner un profil par défaut 
    ou laisser les vues spécifiques s'en charger.
    """
    if created:
        # Si c'est un superutilisateur, on ne crée pas de profil Etudiant/Prof
        if instance.is_superuser:
            pass 
        # Note : Pour l'étudiant, le profil est créé dans la vue 'inscription_etudiant'
        # Pour l'enseignant, il est créé dans 'admin_ajouter_enseignant'
        # Ce signal sert surtout de filet de sécurité.
        pass

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """Sauvegarde automatique du profil lié quand le User est modifié"""
    if hasattr(instance, 'etudiant'):
        instance.etudiant.save()
    if hasattr(instance, 'enseignant'):
        instance.enseignant.save()

# Exemple d'utilisation de authenticate
# authenticate(username='le_user', password='le_mdp')

# Exemple d'utilisation de User.objects.get
# (Ne pas exécuter automatiquement au démarrage de Django)
def exemple_utilisateur():
    try:
        u = User.objects.get(username='le_user')
    except User.DoesNotExist:
        print("Utilisateur non trouvé: le_user")
    else:
        print("is_active:", u.is_active)
        print("is_staff:", u.is_staff)
        print("is_superuser:", u.is_superuser)
        print("hasattr enseignant:", hasattr(u, 'enseignant'))
        if hasattr(u, 'enseignant'):
            print("Enseignant exist:", u.enseignant, "specialite:", u.enseignant.specialite)

# Exemple d'utilisation de User.objects.create_user
# (à exécuter manuellement dans shell via gestion.signals.exemple_utilisateur() si nécessaire)