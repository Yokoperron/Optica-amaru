"""Avisos al cliente particular durante su solicitud de lentes (los lentes se retiran en la óptica)."""
from django.urls import reverse

from opticaApp.services_convenios import enviar_correo_multiformato


def avisar_lista_para_retiro(solicitud, request=None):
    """Le cuenta al cliente que sus lentes están listos y qué debe llevar. Devuelve True si el correo salió."""
    ruta = reverse('consultar_estado')
    enviado, _ = enviar_correo_multiformato(
        asunto='Óptica Amaru · Tus lentes están listos para retirar',
        template_txt='solicitudes/emails/lista_retiro.txt',
        template_html='solicitudes/emails/lista_retiro.html',
        contexto={
            'solicitud': solicitud,
            'cliente': solicitud.cliente,
            'url_estado': request.build_absolute_uri(ruta) if request is not None else ruta,
        },
        destinatario=solicitud.cliente.email,
    )
    return enviado
