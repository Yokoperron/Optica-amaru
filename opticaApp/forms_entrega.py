"""Formulario de recepción de lentes: quién retira, su RUT y su firma en pantalla."""
import base64
import binascii

from django import forms
from django.core.files.base import ContentFile

from opticaApp.forms import rut_valido


class ConstanciaEntregaForm(forms.Form):
    receptor_nombre = forms.CharField(
        label='Nombre de quien retira',
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        error_messages={'required': 'Indica el nombre de quien retira los lentes.'},
    )
    receptor_rut = forms.CharField(
        label='RUT de quien retira',
        max_length=15,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '12.345.678-5', 'data-rut-input': 'true'}),
        error_messages={'required': 'Indica el RUT de quien retira los lentes.'},
    )
    observacion = forms.CharField(
        label='Observación (opcional)',
        required=False,
        max_length=250,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: cédula verificada conforme'}),
    )
    firma_data = forms.CharField(required=False, widget=forms.HiddenInput())

    def clean_receptor_nombre(self):
        return self.cleaned_data['receptor_nombre'].strip()

    def clean_receptor_rut(self):
        rut = rut_valido(self.cleaned_data['receptor_rut'])
        if rut is None:
            raise forms.ValidationError('El RUT de quien retira no es válido.')
        return rut

    def clean(self):
        datos = super().clean()
        if self.firma_bytes() is None:
            self.add_error('firma_data', 'Falta la firma de quien retira. Debe dibujarla en el recuadro.')
        return datos

    def firma_bytes(self):
        """Devuelve los bytes del PNG de la firma, o None si no es válida."""
        crudo = (self.cleaned_data.get('firma_data') or '').strip()
        prefijo = 'data:image/png;base64,'
        if not crudo.startswith(prefijo):
            return None
        try:
            datos = base64.b64decode(crudo[len(prefijo):], validate=True)
        except (binascii.Error, ValueError):
            return None
        # Un PNG con la firma dibujada pesa bastante más que uno en blanco.
        if not datos.startswith(b'\x89PNG') or len(datos) < 1200 or len(datos) > 600 * 1024:
            return None
        return datos

    def errores_en_texto(self):
        """Los mensajes de error en una sola línea, para mostrarlos como aviso."""
        return ' '.join(str(e) for lista in self.errors.values() for e in lista)

    def firma_archivo(self, nombre):
        datos = self.firma_bytes()
        return ContentFile(datos, name=nombre) if datos else None
