"""Guarda la constancia de entrega (quién retiró y su firma)."""
import uuid

from opticaApp.models import ConstanciaEntrega


def guardar_constancia(form, usuario, solicitud=None, solicitud_convenio=None, pedido_empresa=None):
    """Crea la constancia con los datos ya validados del formulario de entrega."""
    constancia = ConstanciaEntrega(
        solicitud=solicitud,
        solicitud_convenio=solicitud_convenio,
        pedido_empresa=pedido_empresa,
        receptor_nombre=form.cleaned_data['receptor_nombre'],
        receptor_rut=form.cleaned_data['receptor_rut'],
        observacion=form.cleaned_data.get('observacion', ''),
        registrado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
    )
    constancia.firma = form.firma_archivo(f'firma-entrega-{uuid.uuid4().hex[:12]}.png')
    constancia.save()
    return constancia
