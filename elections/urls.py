from django.urls import path
from . import views

app_name = 'elections'

urlpatterns = [
    path('', views.gestion, name='gestion'),
    path('<int:pk>/statut/<str:action>/', views.changer_statut, name='changer_statut'),
]
