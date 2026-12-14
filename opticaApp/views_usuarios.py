# pantallas para la gerente (superusuaria) para que gestione el personal

from functools import wraps #este import hace que su funcion envuelta conserve su nombre original

from django.contrib.auth.decorators import login_required #revisa que haya una sesion iniciada
from django.contrib.auth.models import User #la tabla de usuario del personal
from django.core.exceptions import PermissionDenied # provoca el error 403
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST # solo acepta envios POST (botones con formulario)
from .forms_usuarios import NuevoUsuarioForm, LoginPersonalForm
from django.contrib.auth.views import LoginView  # vista de inicio de sesión que Django ya trae
from django.urls import reverse
from django.contrib import messages


# Inicio de sesión del personal, con el diseño de Óptica Amaru.
# Reemplaza la pantalla del administrador de Django (la dirección /admin/login/ sigue siendo la misma,
# así que LOGIN_URL no cambia).
class LoginPersonalView(LoginView):
    template_name = 'login_personal.html'
    authentication_form = LoginPersonalForm
    redirect_authenticated_user = True  # si ya inició sesión, lo manda directo al panel

    def get_default_redirect_url(self):
        # sin "next", el personal llega a la lista de solicitudes
        return reverse('lista_solicitudes')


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


# vista 3 desactivar o reactivar una cuenta del personal

@solo_superusuaria
@require_POST # solo se puede usar apretando el boton, no escribiendo la direccion
def cambiar_estado_usuario(request, pk):
    usuario = get_object_or_404(User, pk=pk)

    # Protecciones para que nadie se quede sin acceso por error
    if usuario == request.user:
        messages.error(request, 'No puedes desactivar tu propia cuenta.')
        return redirect('gestion_usuarios')
    if usuario.is_superuser:
        messages.error(request, 'No se puede desactivar una cuenta de gerencia desde esta pantalla.')
        return redirect('gestion_usuarios')

    # Si estaba activo pasa a desactivado, y al reves. La cuenta no se borra.
    usuario.is_active = not usuario.is_active
    usuario.save(update_fields=['is_active'])
    if usuario.is_active:
        messages.success(request, f'La cuenta "{usuario.username}" fue reactivada.')
    else:
        messages.success(request, f'La cuenta "{usuario.username}" fue desactivada.')
    return redirect('gestion_usuarios')
