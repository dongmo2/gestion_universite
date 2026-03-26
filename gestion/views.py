from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import HttpResponse
from django.template.loader import get_template
from django.core.mail import send_mail
from xhtml2pdf import pisa  # Pour l'export PDF
from .models import *
from .forms import EtudiantInscriptionForm, EnseignantForm, NoteForm, RequeteForm, DisponibiliteForm

# --- SÉCURITÉ : FILTRES PAR RÔLE ---
def est_admin(user):
    return user.is_authenticated and user.is_superuser

def est_enseignant(user):
    return user.is_authenticated and hasattr(user, 'enseignant')

def est_etudiant(user):
    return user.is_authenticated and hasattr(user, 'etudiant')

def home_public(request):
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')
    return render(request, 'base.html')

# --- AIGUILLAGE APRÈS CONNEXION ---
@login_required
def dashboard_redirect(request):
    if est_admin(request.user):
        return redirect('admin_dashboard')
    if est_enseignant(request.user):
        return redirect('enseignant_home')
    if est_etudiant(request.user):
        return redirect('etudiant_home')
    messages.error(request, "Vous n'avez pas de rôle défini. Contactez l'administrateur.")
    return redirect('login')

def index(request):
    return render(request, 'index.html')


# ================= ACTEUR : ÉTUDIANT =================


def inscription_etudiant(request):
    if request.method == 'POST':
        form = EtudiantInscriptionForm(request.POST)
        if form.is_valid():
            user = form.save()
            Etudiant.objects.create(
                user=user, 
                classe=form.cleaned_data['classe'], 
                matricule=form.cleaned_data['matricule']
            )
            messages.success(request, "Inscription réussie !")
            return redirect('login')
    else: form = EtudiantInscriptionForm()
    return render(request, 'registration/inscription.html', {'form': form})

@login_required
@user_passes_test(est_etudiant)
def etudiant_home(request):
    etudiant = request.user.etudiant
    context = {
        'emploi': Seance.objects.filter(classe=etudiant.classe).order_by('jour', 'heure_debut'),
        'notes': Note.objects.filter(etudiant=etudiant),
        'requetes': Requete.objects.filter(etudiant=etudiant).order_by('-date_envoi'),
    }
    return render(request, 'etudiant_dash/home.html', context)

@login_required
@user_passes_test(est_etudiant)
def envoyer_requete(request):
    if request.method == 'POST':
        form = RequeteForm(request.POST, request.FILES)
        if form.is_valid():
            requete = form.save(commit=False)
            requete.etudiant = request.user.etudiant
            requete.save()
            messages.success(request, "Requête transmise à l'administration.")
            return redirect('etudiant_home')
    return render(request, 'etudiant_dash/form_requete.html', {'form': RequeteForm()})

# ================= ACTEUR : ENSEIGNANT =================

@login_required
@user_passes_test(est_enseignant)
def enseignant_home(request):
    prof = request.user.enseignant
    cours_prof = Cours.objects.filter(seance__enseignant=prof).distinct()

    notes = Note.objects.filter(cours__in=cours_prof).select_related(
        'etudiant', 'cours', 'etudiant__classe', 'etudiant__classe__filiere', 'etudiant__classe__niveau'
    )

    departements = Departement.objects.all()
    filieres = Filiere.objects.all()
    niveaux = Niveau.objects.all()

    dep_id = request.GET.get('departement')
    fil_id = request.GET.get('filiere')
    niv_id = request.GET.get('niveau')
    cours_id = request.GET.get('cours')

    if dep_id:
        notes = notes.filter(etudiant__classe__filiere__departement_id=dep_id)
    if fil_id:
        notes = notes.filter(etudiant__classe__filiere_id=fil_id)
    if niv_id:
        notes = notes.filter(etudiant__classe__niveau_id=niv_id)
    if cours_id:
        notes = notes.filter(cours_id=cours_id)

    # Disponibilités enseignant (création et affichage)
    if request.method == 'POST' and 'disponibilite_submit' in request.POST:
        dispo_form = DisponibiliteForm(request.POST)
        if dispo_form.is_valid():
            dispo = dispo_form.save(commit=False)
            dispo.enseignant = prof
            try:
                dispo.full_clean()
                dispo.save()

                # Notification admin
                admin_emails = list(User.objects.filter(is_superuser=True).exclude(email='').values_list('email', flat=True))
                if admin_emails:
                    send_mail(
                        'Nouvelle disponibilité enseignant',
                        f"{prof.user.get_full_name()} a enregistré une disponibilité pour le cours '{dispo.cours.libelle if dispo.cours else 'Non défini'}' le {dispo.jour} de {dispo.heure_debut} à {dispo.heure_fin}.",
                        'no-reply@universite.local',
                        admin_emails,
                        fail_silently=True,
                    )

                messages.success(request, 'Disponibilité enregistrée.')
                return redirect('enseignant_home')
            except Exception as e:
                dispo_form.add_error(None, e)
    else:
        dispo_form = DisponibiliteForm()

    disponibilites = Disponibilite.objects.filter(enseignant=prof).order_by('jour', 'heure_debut')

    context = {
        'planning': Seance.objects.filter(enseignant=prof).order_by('jour'),
        'mes_notes': notes.order_by('cours__libelle', 'etudiant__user__last_name'),
        'etudiants': Etudiant.objects.all(),
        'cours': cours_prof,
        'departements': departements,
        'filieres': filieres,
        'niveaux': niveaux,
        'filter_departement': dep_id,
        'filter_filiere': fil_id,
        'filter_niveau': niv_id,
        'filter_cours': cours_id,
        'disponibilite_form': dispo_form,
        'disponibilites': disponibilites,
    }
    return render(request, 'prof_dash/home.html', context)

@login_required
@user_passes_test(est_enseignant)
def saisir_note(request):
    if request.method == 'POST':
        form = NoteForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Note enregistrée avec succès.")
            return redirect('enseignant_home')
    else:
        form = NoteForm()
    return render(request, 'prof_dash/saisir_note.html', {'form': form})

# ================= ACTEUR : ADMINISTRATEUR (GESTION TOTALE) =================

@login_required
@user_passes_test(est_admin)
def admin_dashboard(request):
    """Vue centrale regroupant toutes les statistiques et listes"""
    context = {
        'requetes': Requete.objects.filter(statut='ATTENTE'),
        'disponibilites': Disponibilite.objects.filter(statut='ATTENTE').select_related('enseignant', 'cours'),
        'total_etudiants': Etudiant.objects.count(),
        'total_profs': Enseignant.objects.count(),
        'campuses': Campus.objects.all(),
        'departements': Departement.objects.all(),
        'filieres': Filiere.objects.all(),
        'niveaux': Niveau.objects.all(),
        'classes': Classe.objects.all(),
        'salles': Salle.objects.all(),
        'cours': Cours.objects.all(),
        'enseignants': Enseignant.objects.all(),
        'total_profs_list': Enseignant.objects.all(),
        'emplois': Seance.objects.all().order_by('classe', 'jour'),
    }
    return render(request, 'admin_dash/home.html', context)

# --- ACTIONS CRUD ADMIN ---

@user_passes_test(est_admin)
def admin_ajouter_entite(request, type_entite):
    """Vue générique pour ajouter Campus, Salle, Dept, Filière, Classe, Cours, Niveau"""
    if request.method == 'POST':
        try:
            if type_entite == 'campus':
                adresse = request.POST.get('adresse', '') or ''
                Campus.objects.create(nom=request.POST.get('nom'), adresse=adresse)
            elif type_entite == 'salle':
                cp_id = request.POST.get('cp_id')
                if not cp_id:
                    messages.error(request, "Sélectionnez un campus pour la salle.")
                    return redirect('admin_dashboard')
                capacite_raw = request.POST.get('capa')
                try:
                    capacite = int(capacite_raw) if capacite_raw else 30
                except ValueError:
                    capacite = 30
                Salle.objects.create(nom=request.POST.get('nom'), capacite=capacite, campus_id=cp_id)
            elif type_entite in ('dept', 'departement'):
                Departement.objects.create(nom=request.POST.get('nom'))
            elif type_entite == 'filiere':
                dp_id = request.POST.get('dp_id')
                if not dp_id:
                    messages.error(request, "Sélectionnez un département pour la filière.")
                    return redirect('admin_dashboard')
                Filiere.objects.create(nom=request.POST.get('nom'), departement_id=dp_id)
            elif type_entite == 'niveau':
                Niveau.objects.create(libelle=request.POST.get('nom'), description=request.POST.get('description', ''))
            elif type_entite == 'classe':
                fl_id = request.POST.get('fl_id')
                niv_id = request.POST.get('niv_id')
                if not fl_id:
                    messages.error(request, "Sélectionnez une filière pour la classe.")
                    return redirect('admin_dashboard')
                classe = Classe(libelle=request.POST.get('nom'), filiere_id=fl_id)
                if niv_id:
                    classe.niveau_id = niv_id
                classe.save()
            elif type_entite == 'cours':
                Cours.objects.create(libelle=request.POST.get('nom'), code_ue=request.POST.get('code'))
            elif type_entite == 'enseignant':
                username = request.POST.get('username')
                password = request.POST.get('password')
                if not username or not password:
                    messages.error(request, "Nom d'utilisateur et mot de passe nécessaires pour créer un enseignant.")
                    return redirect('admin_dashboard')
                if User.objects.filter(username=username).exists():
                    messages.error(request, "Ce nom d'utilisateur existe déjà.")
                    return redirect('admin_dashboard')
                user = User.objects.create_user(username=username, password=password,
                                                first_name=request.POST.get('first_name', ''),
                                                last_name=request.POST.get('last_name', ''),
                                                email=request.POST.get('email', ''),
                                                is_staff=True)
                Enseignant.objects.create(user=user, specialite=request.POST.get('specialite', ''))
            else:
                messages.error(request, f"Type d'entité inconnu : {type_entite}.")
                return redirect('admin_dashboard')
            messages.success(request, f"Ajout de {type_entite} réussi.")
        except Exception as e:
            messages.error(request, f"Impossible d'ajouter {type_entite} : {e}")
    return redirect('admin_dashboard')

@user_passes_test(est_admin)
def admin_ajouter_enseignant(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        first_name = request.POST.get('first_name', '')
        last_name = request.POST.get('last_name', '')
        specialite = request.POST.get('specialite', '')
        email = request.POST.get('email', '')

        if not username or not password:
            messages.error(request, "Nom d'utilisateur et mot de passe obligatoires pour l'enseignant.")
            return redirect('admin_dashboard')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Ce nom d'utilisateur existe déjà.")
            return redirect('admin_dashboard')

        user = User.objects.create_user(username=username, password=password,
                                        first_name=first_name, last_name=last_name,
                                        email=email, is_staff=True)
        Enseignant.objects.create(user=user, specialite=specialite)

        # notification email pour l'enseignant
        from django.core.mail import send_mail
        if email:
            send_mail(
                'Création de votre compte enseignant',
                f"Bonjour {first_name},\nVotre compte enseignant a été créé.\nLogin: {username}\nMot de passe : {password}",
                'no-reply@universite.local',
                [email],
                fail_silently=True,
            )

        messages.success(request, "Enseignant créé avec succès.")
    return redirect('admin_dashboard')


@user_passes_test(est_admin)
def admin_ajouter_seance(request):
    """Planification avec validation des conflits (Models.py clean)"""
    if request.method == 'POST':
        try:
            s = Seance(
                jour=request.POST.get('jour'),
                heure_debut=request.POST.get('debut'),
                heure_fin=request.POST.get('fin'),
                cours_id=request.POST.get('cours'),
                enseignant_id=request.POST.get('prof'),
                classe_id=request.POST.get('classe'),
                salle_id=request.POST.get('salle')
            )
            s.full_clean() 
            s.save()
            messages.success(request, "Séance ajoutée à l'emploi du temps.")
        except Exception as e:
            messages.error(request, f"Erreur de conflit : {e}")
    return redirect('admin_dashboard')

from django.core.mail import send_mail

@user_passes_test(est_admin)
def admin_traiter_requete(request, pk, decision):
    req = get_object_or_404(Requete, pk=pk)

    if decision == 'valider':
        req.statut = 'TRAITE'
        subject = 'Votre requête a été traitée'
        status_word = 'validée'
        body = f"Bonjour {req.etudiant.user.first_name},\n\nVotre requête '{req.objet}' a été validée.\n\nMessage de l'administration :\n{req.message}\n\nCordialement,\nService administratif"
    elif decision == 'rejeter':
        req.statut = 'REJETE'
        subject = 'Votre requête a été rejetée'
        status_word = 'rejetée'
        body = f"Bonjour {req.etudiant.user.first_name},\n\nVotre requête '{req.objet}' a été rejetée.\n\nMessage de l'administration :\n{req.message}\n\nCordialement,\nService administratif"
    else:
        messages.error(request, 'Action inconnue pour le traitement de la requête.')
        return redirect('admin_dashboard')

    req.save()

    if req.etudiant.user.email:
        send_mail(
            subject,
            body,
            'no-reply@universite.local',
            [req.etudiant.user.email],
            fail_silently=True,
        )
        messages.success(request, f"Requête {status_word} et l'étudiant a été notifié par e-mail.")
    else:
        messages.warning(request, "Requête traitée, mais l'étudiant n'a pas d'email pour la notification.")

    return redirect('admin_dashboard')

@user_passes_test(est_admin)
def admin_traiter_disponibilite(request, pk, decision):
    dispo = get_object_or_404(Disponibilite, pk=pk)
    if decision == 'valider':
        # vérifier encore le verrou sur la même UE/créneau
        conflit = Disponibilite.objects.filter(
            jour=dispo.jour,
            cours=dispo.cours,
            heure_debut__lt=dispo.heure_fin,
            heure_fin__gt=dispo.heure_debut,
            statut='VALIDE'
        ).exclude(pk=dispo.pk)

        if conflit.exists():
            messages.error(request, 'Impossible de valider : le créneau est déjà occupé.')
            dispo.statut = 'REJETE'
            dispo.save()
        else:
            dispo.statut = 'VALIDE'
            dispo.save()
            messages.success(request, 'Disponibilité validée.')
    elif decision == 'rejeter':
        dispo.statut = 'REJETE'
        dispo.save()
        messages.success(request, 'Disponibilité rejetée.')
    else:
        messages.error(request, 'Action inconnue pour disponibilité.')

    return redirect('admin_dashboard')

@login_required
@user_passes_test(est_admin)
def admin_supprimer_element(request, modele, pk):
    """Suppression générique des entités gérées par l'admin."""
    modele_map = {
        'campus': Campus,
        'salle': Salle,
        'departement': Departement,
        'filiere': Filiere,
        'classe': Classe,
        'cours': Cours,
        'seance': Seance,
        'requete': Requete,
        'etudiant': Etudiant,
        'enseignant': Enseignant,
    }
    ModelClass = modele_map.get(modele.lower())
    if not ModelClass:
        messages.error(request, f"Modèle inconnu : {modele}.")
        return redirect('admin_dashboard')

    instance = get_object_or_404(ModelClass, pk=pk)
    instance.delete()
    messages.success(request, f"{modele.capitalize()} supprimé(e) avec succès.")
    return redirect('admin_dashboard')

# --- GÉNÉRATION PDF ---

@login_required
def generer_pdf_emploi(request, classe_id):
    classe = get_object_or_404(Classe, pk=classe_id)
    seances = Seance.objects.filter(classe=classe).order_by('jour', 'heure_debut')
    template_path = 'admin_dash/emploi_pdf.html'
    context = {'seances': seances, 'classe': classe}
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="Emploi_{classe.libelle}.pdf"'
    template = get_template(template_path)
    html = template.render(context)
    pisa_status = pisa.CreatePDF(html, dest=response)
    return response if not pisa_status.err else HttpResponse("Erreur PDF", status=500)