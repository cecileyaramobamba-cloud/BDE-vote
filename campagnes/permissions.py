from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def role_requis(*roles):
    """Réserve une vue aux utilisateurs connectés dont le rôle est dans `roles`.

    Version provisoire : quand B publie le décorateur commun (app comptes),
    remplacer l'import dans views.py par le sien.
    """

    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if getattr(request.user, "role", None) not in roles:
                raise PermissionDenied
            return vue(request, *args, **kwargs)

        return enveloppe

    return decorateur
