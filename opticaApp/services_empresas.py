"""Avisos por correo a la empresa que hace un pedido de lentes para sus trabajadores."""
from django.urls import reverse

from opticaApp.services_convenios import enviar_correo_multiformato


def notificar_pedido_empresa(pedido, titulo, mensaje, request=None):
    """Envía a la persona de contacto el estado de su pedido, con su código y un enlace directo.

    Devuelve True si el correo salió. Si no hay correo configurado o falla el envío,
    no interrumpe nada: el pedido igual queda guardado.
    """
    ruta = reverse('detalle_pedido_empresa', args=[pedido.codigo]) + f'?token={pedido.token_empresa}'
    ruta_garantias = reverse('garantias_publico')
    ruta_pago = reverse('pagar_pedido_empresa', args=[pedido.codigo]) + f'?token={pedido.token_empresa}'
    url_pedido = request.build_absolute_uri(ruta) if request is not None else ruta
    url_garantias = request.build_absolute_uri(ruta_garantias) if request is not None else ruta_garantias
    url_pago = request.build_absolute_uri(ruta_pago) if request is not None else ruta_pago
    enviado, _ = enviar_correo_multiformato(
        asunto=f'Óptica Amaru · {titulo}',
        template_txt='empresas/emails/pedido_estado.txt',
        template_html='empresas/emails/pedido_estado.html',
        contexto={
            'pedido': pedido,
            'titulo': titulo,
            'mensaje': mensaje,
            'url_pedido': url_pedido,
            'url_garantias': url_garantias,
            'url_pago': url_pago,
            'pendiente_pago': pedido.estado == 'pendiente_pago',
            'entregado': pedido.estado == 'entregado',
        },
        destinatario=pedido.contacto_correo,
    )
    return enviado
