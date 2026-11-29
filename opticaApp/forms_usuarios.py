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

    