from django import forms
from django.contrib.auth.forms import UserCreationForm # es una herramienta para crear usuarios 
from django.contrib.auth.models import Group, User # group tabala de grupos o sea roles, y user para tabla de usuarios


class NuevoUsuarioForm(UserCreationForm): # esta clase parte desde usercreationform pero le agregaremos otros campos

    rol = forms.ModelChoiceField(
        queryset = Group.objects.order_by('name'),
        label = 'Rol',
        empty_label= 'Selecciona un rol'
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')
        labels = {...}

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)
        self.fields['password1'].label = 'Contraseña'
        self.fields['password2'].label = 'Repetir contraseña'
        self.fields['email'].required = False
        for campo in self.fields.values():
            campo.widget.attrs['class'] = 'form-select' if isinstance(campo, forms.ModelChoiceField) else 'form-control'


    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.is_staff = True
        if commit:
            usuario.save()
            usuario.groups.set([self.cleaned_data['rol']])
        return usuario

    

# Formulario de inicio de sesión del personal.
# Es el de Django, pero solo deja entrar a quien está marcado como personal (is_staff),
# igual que hacía la pantalla antigua del administrador de Django.
from django.contrib.auth.forms import AuthenticationForm  # noqa: E402


class LoginPersonalForm(AuthenticationForm):
    error_messages = {
        'invalid_login': 'Usuario o contraseña incorrectos. Revisa los datos e inténtalo de nuevo.',
        'inactive': 'Esta cuenta está desactivada. Habla con la gerente de la óptica.',
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'Usuario'
        self.fields['username'].widget.attrs.update(
            {'class': 'form-control', 'autofocus': True, 'autocomplete': 'username'})
        self.fields['password'].label = 'Contraseña'
        self.fields['password'].widget.attrs.update(
            {'class': 'form-control', 'autocomplete': 'current-password'})

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)  # revisa que la cuenta esté activa
        if not user.is_staff:
            raise forms.ValidationError(
                'Esta cuenta no tiene acceso al panel del personal.', code='no_staff')
