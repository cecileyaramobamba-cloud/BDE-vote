from django.urls import path
from django.contrib.auth import views as auth_views
from . import views, views_import

urlpatterns = [
    path('login/', auth_views.LoginView.as_view(template_name='comptes/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('etudiants/importer/', views_import.importer_etudiants_view, name='importer_etudiants'),
    path('etudiants/identifiants/', views_import.telecharger_identifiants, name='telecharger_identifiants'),
    path('', views.home, name='home'),
]
