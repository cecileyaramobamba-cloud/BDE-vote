from django.urls import path
from . import views

app_name = 'resultats'

urlpatterns = [
    path('<int:election_id>/', views.resultats, name='resultats'),
    path('<int:election_id>/export/', views.export_csv, name='export_csv'),
]