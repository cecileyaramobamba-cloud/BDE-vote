from django.db import models
from elections.models import Election
from campagnes.models import ListeCandidate

class Bulletin(models.Model):
    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name='bulletins')
    liste = models.ForeignKey(ListeCandidate, on_delete=models.SET_NULL, null=True, blank=True, related_name='bulletins', help_text="Vide = vote blanc")
    # AUCUN lien vers l'électeur

    class Meta:
        verbose_name = "Bulletin"
        verbose_name_plural = "Bulletins"