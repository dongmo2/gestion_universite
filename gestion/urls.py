from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.index, name='index'),  # LA PAGE D'ACCUEIL
    # --- AUTHENTIFICATION ---
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('inscription/', views.inscription_etudiant, name='inscription'),
    path('', views.home_public, name='home_public'),
    path('dashboard/', views.dashboard_redirect, name='dashboard_redirect'),

    # --- ESPACE ÉTUDIANT ---
    path('etudiant/home/', views.etudiant_home, name='etudiant_home'),
    path('etudiant/requete/envoyer/', views.envoyer_requete, name='envoyer_requete'),

    # --- ESPACE ENSEIGNANT ---
    path('prof/home/', views.enseignant_home, name='enseignant_home'),
    path('prof/note/saisir/', views.saisir_note, name='saisir_note'),

    # --- ESPACE ADMINISTRATEUR (DASHBOARD CENTRAL) ---
    path('admin-portail/', views.admin_dashboard, name='admin_dashboard'),
    
    # Actions de traitement (Requêtes)
    path('admin-portail/requete/<int:pk>/<str:decision>/', views.admin_traiter_requete, name='admin_traiter_requete'),
    path('admin-portail/disponibilite/<int:pk>/<str:decision>/', views.admin_traiter_disponibilite, name='admin_traiter_disponibilite'),

    # Actions CRUD (Ajouts rapides via le dashboard)
    path('admin-portail/ajouter/<str:type_entite>/', views.admin_ajouter_entite, name='admin_ajouter_entite'),
    path('admin-portail/ajouter/enseignant/', views.admin_ajouter_enseignant, name='admin_ajouter_enseignant'),
    path('admin-portail/seance/planifier/', views.admin_ajouter_seance, name='admin_ajouter_seance'),

    # Actions de Suppression (Générique)
    path('admin-portail/supprimer/<str:modele>/<int:pk>/', views.admin_supprimer_element, name='admin_delete'),

    # --- EXPORTS & DOCUMENTS ---
    path('export/pdf/emploi/<int:classe_id>/', views.generer_pdf_emploi, name='generer_pdf'),
]