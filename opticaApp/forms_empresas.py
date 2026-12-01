from django import forms
from django.utils import timezone

from opticaApp.forms import rut_valido
from opticaApp.models import DetallePedidoEmpresa, Garantia, PedidoEmpresarial, ReclamoGarantia


class PedidoEmpresarialForm(forms.ModelForm):
    class Meta:
        model = PedidoEmpresarial
        fields = [
            'empresa_nombre',
            'empresa_rut',
            'contacto_nombre',
            'contacto_correo',
            'contacto_telefono',
            'direccion_despacho',
            'notas',
        ]
        widgets = {
            'empresa_nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: Constructora Andes SpA'}),
            'empresa_rut': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '76.123.456-0'}),
            'contacto_nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre de quien coordina'}),
            'contacto_correo': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'prevencion@empresa.cl'}),
            'contacto_telefono': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+56 9 1234 5678'}),
            'direccion_despacho': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Dirección de entrega o retiro'}),
            'notas': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Indicaciones generales del pedido (opcional)'}),
        }

    def clean_empresa_rut(self):
        rut = rut_valido(self.cleaned_data.get('empresa_rut', ''))
        if not rut:
            raise forms.ValidationError('El RUT de la empresa no es válido.')
        return rut


class SubirRecetaTrabajadorForm(forms.ModelForm):
    acepta_datos_trabajador = forms.BooleanField(
        required=True,
        label='Autorizo el uso de mi receta médica exclusivamente para la confección de mis lentes (Ley 19.628).',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )

    class Meta:
        model = DetallePedidoEmpresa
        fields = ['receta', 'indicaciones_opticas', 'acepta_datos_trabajador']
        widgets = {
            'receta': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': '.pdf,image/*'}),
            'indicaciones_opticas': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Ej: Uso permanente, distancia pupilar, observaciones del oftalmólogo (opcional)',
            }),
        }

    def clean_receta(self):
        archivo = self.cleaned_data.get('receta')
        if not archivo:
            raise forms.ValidationError('Debes adjuntar la foto o PDF de tu receta.')
        return archivo


class ReclamoGarantiaForm(forms.ModelForm):
    class Meta:
        model = ReclamoGarantia
        fields = ['motivo', 'descripcion', 'evidencia', 'correo_contacto', 'telefono_contacto']
        widgets = {
            'motivo': forms.Select(attrs={'class': 'form-select'}),
            'descripcion': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Describe el problema ocurrido con el marco o los cristales',
            }),
            'evidencia': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'image/*,.pdf'}),
            'correo_contacto': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'tu@correo.cl'}),
            'telefono_contacto': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+56 9 ... (opcional)'}),
        }


class GarantiaManualForm(forms.ModelForm):
    class Meta:
        model = Garantia
        fields = [
            'titular_nombre',
            'titular_rut',
            'empresa_nombre',
            'producto',
            'meses_vigencia',
            'cobertura',
            'fecha_inicio',
        ]
        widgets = {
            'titular_nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'titular_rut': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '12.345.678-9'}),
            'empresa_nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Opcional si es cliente particular'}),
            'producto': forms.Select(attrs={'class': 'form-select'}),
            'meses_vigencia': forms.NumberInput(attrs={'class': 'form-control', 'min': '1', 'value': '6'}),
            'cobertura': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'fecha_inicio': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.initial.get('fecha_inicio'):
            self.initial['fecha_inicio'] = timezone.localdate()

    def clean_titular_rut(self):
        rut = rut_valido(self.cleaned_data.get('titular_rut', ''))
        if not rut:
            raise forms.ValidationError('El RUT del titular no es válido.')
        return rut


class ResolverReclamoGarantiaForm(forms.ModelForm):
    class Meta:
        model = ReclamoGarantia
        fields = ['estado', 'respuesta_optica']
        widgets = {
            'estado': forms.Select(attrs={'class': 'form-select'}),
            'respuesta_optica': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Resolución técnica, fecha de retiro o motivo de rechazo',
            }),
        }
