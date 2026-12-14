"""Activación de garantías al entregar un lente y aviso al cliente.

La garantía nace sola cuando el lente se entrega (el personal marca "Entregada").
El cliente no recibe el código interno GAR-...: para consultarla usa el código de
su compra (el que ya tiene) y su RUT.
"""
from urllib.parse import urlencode

from django.urls import reverse

from opticaApp.models import Garantia
from opticaApp.services_convenios import enviar_correo_multiformato


def url_consulta_garantia(codigo_compra, request=None):
    """Enlace a la pantalla de garantías con el código de la compra ya escrito."""
    ruta = reverse('garantias_publico') + '?' + urlencode({'codigo': codigo_compra})
    return request.build_absolute_uri(ruta) if request is not None else ruta


def activar_garantia_solicitud(solicitud, request=None):
    """Crea la garantía de un cliente particular y le avisa por correo.

    Devuelve (garantia, correo_enviado). Si ya existía o el lente no tiene garantía,
    no envía nada.
    """
    garantia, creada = Garantia.crear_para_solicitud(solicitud)
    if not garantia or not creada:
        return garantia, False
    enviado, _ = enviar_correo_multiformato(
        asunto='Óptica Amaru · Tu garantía ya está activa',
        template_txt='garantias/emails/garantia_activa.txt',
        template_html='garantias/emails/garantia_activa.html',
        contexto={
            'garantia': garantia,
            'cliente': solicitud.cliente,
            'codigo_compra': solicitud.folio,
            'url_garantia': url_consulta_garantia(solicitud.folio, request),
        },
        destinatario=solicitud.cliente.email,
    )
    return garantia, enviado
