# pantallas para la gerente (superusuaria) para que gestione el personal

from functools import wraps #este import hace que su funcion envuelta conserve su nombre original

from django.contrib.auth.decorators import login_required #revisa que haya una sesion iniciada
from django.contrib.auth.models import User #la tabla de usuario del personal
from django.core.exceptions import PermissionDenied # provoca el error 403
from django.shortcuts import render, redirect
from .forms_usuarios import NuevoUsuarioForm
from django.contrib import messages


# este decorador sirve solo deja pasar al super usuaria para que gestione

def solo_superusuaria(vista):
    @wraps(vista)
    @login_required
    def envoltura(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return vista(request, *args, **kwargs)
    return envoltura

# vista 1 lista del personal (solo lectura)
@solo_superusuaria
def gestion_usuarios(request):
    usuarios = User.objects.prefetch_related('groups').order_by('username')
    return render(request, 'usuarios/lista_usuarios.html', {'usuarios': usuarios})


#vista 2 crear una persona nueva del personal

@solo_superusuaria # solo la gerente puede crear usuarios
def crear_usuario(request):
    
    if request.method == 'POST':
        # La gerente envió el formulario: lo llenamos con sus datos y lo validamos
        form = NuevoUsuarioForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            messages.success(request, f'Usuario "{usuario.username}" creado correctamente.')
            return redirect('gestion_usuarios')
    else:
        # Entró a la página por primera vez: formulario vacío
        form = NuevoUsuarioForm()

    return render(request, 'usuarios/crear_usuario.html', {'form': form})