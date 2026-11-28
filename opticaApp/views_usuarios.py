from functools import wraps #este import hace que su funcion envuelta conserve su nombre original

from django.contrib.auth.decorators import login_required #revisa que haya una sesion iniciada
from django.contrib.auth.models import User #la tabla de usuario del personal
from django.core.exceptions import PermissionDenied # provoca el error 403
from django.shortcuts import render


def solo_superusuaria(vista):
    @wraps(vista)
    @login_required
    def envoltura(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return vista(request, *args, **kwargs)
    return envoltura

@solo_superusuaria
def gestion_usuarios(request):
    usuarios = User.objects.prefetch_related('groups').order_by('username')
    return render(request, 'usuarios/lista_usuarios.html', {'usuarios': usuarios})