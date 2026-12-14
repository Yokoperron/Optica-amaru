import tempfile

from django.contrib.auth.models import Permission, User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from .models import DatosBancarios, PedidoEmpresarial, ProductoLente, TipoLente
from .models import ConstanciaEntrega
from .tests_empresas_flujo import rut
from .tests_entrega_util import datos_entrega


def pdf(nombre='pago.pdf'):
    return SimpleUploadedFile(nombre, b'%PDF-1.4 prueba', content_type='application/pdf')


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(), EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    EMAIL_HOST='localhost',
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class PagoPedidoEmpresaTests(TestCase):
    def setUp(self):
        t = TipoLente.objects.create(nombre='Lentes de seguridad')
        self.prod = ProductoLente.objects.create(tipo_lente=t, nombre='Seguridad ANSI', marca='3M', precio=35000, stock=50, publicado=True)
        DatosBancarios.objects.create(titular='Titular Ficticio', rut='11.111.111-1', banco='Banco Prueba',
                                      tipo_cuenta='Cuenta Corriente', numero_cuenta='000000', correo='pagos@prueba.cl')
        self.client.post('/empresas/nuevo/', {
            'empresa_nombre': 'Minera SpA', 'empresa_rut': rut(76123456), 'contacto_nombre': 'Ana',
            'contacto_correo': 'ana@minera.cl', 'contacto_telefono': '+56911112222', 'direccion_despacho': 'Faena', 'notas': '',
            'trabajador_nombre': ['Juan', 'Pedro'], 'trabajador_rut': [rut(12000001), rut(12000002)],
            'producto_id': [str(self.prod.pk)] * 2, 'trabajador_correo': ['', ''], 'trabajador_telefono': ['', ''],
            'cargo_area': ['Op', 'Op'], 'modo_receta': ['sin_receta'] * 2, 'indicaciones_opticas': ['', ''],
        })
        self.pedido = PedidoEmpresarial.objects.get()
        self.url_pago = f'/empresas/pedido/{self.pedido.codigo}/pago/'
        self.url_panel = f'/panel/empresas/{self.pedido.codigo}/'
        self.admin = User.objects.create_superuser('gerente', 'g@x.cl', 'x')

    def test_pedido_nuevo_nace_pendiente_de_pago_con_monto_y_correo_con_enlace(self):
        self.assertEqual(self.pedido.estado, 'pendiente_pago')
        pago = self.pedido.pago_actual
        self.assertEqual(pago.estado, 'Pendiente de pago')
        self.assertEqual(pago.monto, 70000)
        self.assertIn(self.url_pago, mail.outbox[0].body)

    def test_pantalla_de_pago_muestra_datos_bancarios_y_monto_con_miles(self):
        html = self.client.get(self.url_pago).content.decode()
        self.assertIn('Banco Prueba', html)
        self.assertIn('$70.000', html)

    def test_sin_sesion_ni_token_no_se_ve_el_pago(self):
        self.client.logout()
        self.client.cookies.clear()
        r = self.client.get(self.url_pago)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.url, '/empresas/')

    def test_con_enlace_privado_si_se_ve_el_pago(self):
        self.client.cookies.clear()
        r = self.client.get(f'{self.url_pago}?token={self.pedido.token_empresa}')
        self.assertEqual(r.status_code, 200)

    def test_comprobante_invalido_se_rechaza(self):
        r = self.client.post(self.url_pago, {'comprobante': SimpleUploadedFile('virus.exe', b'MZ')})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.pedido.pago_actual.estado, 'Pendiente de pago')

    def test_flujo_pagar_confirmar_y_avanzar(self):
        self.client.post(self.url_pago, {'comprobante': pdf()})
        self.assertEqual(self.pedido.pago_actual.estado, 'Comprobante enviado')

        # No se puede reenviar mientras está en revisión.
        self.client.post(self.url_pago, {'comprobante': pdf('otro.pdf')})
        self.assertEqual(self.pedido.pagos.count(), 1)

        self.client.force_login(self.admin)
        mail.outbox.clear()
        self.client.post(f'{self.url_panel}pago/', {'accion': 'confirmar'})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.pago_actual.estado, 'Pago confirmado')
        self.assertEqual(self.pedido.estado, 'en_revision')     # sin recetas pendientes, pasa directo a revisión
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Pago confirmado', mail.outbox[0].subject)

        self.client.post(self.url_panel, {'accion': 'cambiar_estado', 'estado': 'aprobado'})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, 'aprobado')

    def test_sin_pago_confirmado_el_panel_no_deja_avanzar(self):
        self.client.force_login(self.admin)
        for estado in ('en_revision', 'aprobado', 'en_preparacion', 'listo_despacho', 'entregado'):
            self.client.post(self.url_panel, {'accion': 'cambiar_estado', 'estado': estado})
            self.pedido.refresh_from_db()
            self.assertEqual(self.pedido.estado, 'pendiente_pago', estado)
        self.assertEqual(self.pedido.items.first().garantias.count(), 0)
        # Cancelar sí se puede sin pago.
        self.client.post(self.url_panel, {'accion': 'cambiar_estado', 'estado': 'cancelado'})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, 'cancelado')

    def test_rechazo_pide_motivo_y_permite_reenviar(self):
        self.client.post(self.url_pago, {'comprobante': pdf()})
        self.client.force_login(self.admin)
        self.client.post(f'{self.url_panel}pago/', {'accion': 'rechazar', 'observacion': ''})
        self.assertEqual(self.pedido.pago_actual.estado, 'Comprobante enviado')   # sin motivo no rechaza
        mail.outbox.clear()
        self.client.post(f'{self.url_panel}pago/', {'accion': 'rechazar', 'observacion': 'Monto incorrecto'})
        self.assertEqual(self.pedido.pago_actual.estado, 'Rechazado')
        self.assertIn('Monto incorrecto', mail.outbox[0].body)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, 'pendiente_pago')
        self.client.logout()
        self.client.get(f'{self.url_pago}?token={self.pedido.token_empresa}')
        self.client.post(self.url_pago, {'comprobante': pdf('nuevo.pdf')})
        self.assertEqual(self.pedido.pago_actual.estado, 'Comprobante enviado')

    def test_recetas_pendientes_esperan_hasta_que_se_pague(self):
        self.pedido.items.update(modo_receta='enlace_trabajador', estado_receta='pendiente')
        self.pedido.actualizar_estado_recetas()
        self.assertEqual(self.pedido.estado, 'pendiente_pago')
        self.pedido.pagos.update(estado='Pago confirmado')
        self.pedido.actualizar_estado_recetas()
        self.assertEqual(self.pedido.estado, 'esperando_recetas')

    def test_revisar_pago_exige_permiso_y_post(self):
        self.client.post(self.url_pago, {'comprobante': pdf()})
        u = User.objects.create_user('asist', password='x', is_staff=True)
        u.user_permissions.add(Permission.objects.get(codename='view_solicitud'))
        self.client.force_login(u)
        self.assertEqual(self.client.post(f'{self.url_panel}pago/', {'accion': 'confirmar'}).status_code, 403)
        self.assertEqual(self.pedido.pago_actual.estado, 'Comprobante enviado')
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(f'{self.url_panel}pago/').status_code, 405)

    def test_paginas_del_pedido_y_del_panel_cargan_con_pago(self):
        self.assertContains(self.client.get(f'/empresas/pedido/{self.pedido.codigo}/'), 'Pagar ahora')
        self.client.force_login(self.admin)
        r = self.client.get(self.url_panel)
        self.assertContains(r, 'Estado del pago')
        self.client.post(self.url_pago, {'comprobante': pdf()})
        self.assertContains(self.client.get(self.url_panel), 'Confirmar pago')


    def test_entrega_de_empresa_exige_firma_y_estado_listo_para_retiro(self):
        self.pedido.pagos.update(estado='Pago confirmado')
        self.client.force_login(self.admin)
        url_entrega = f'{self.url_panel}entrega/'
        # Antes de "Listo para retiro" no se puede.
        self.client.post(self.url_panel, {'accion': 'cambiar_estado', 'estado': 'aprobado'})
        self.client.post(url_entrega, datos_entrega('Ana', rut(12000001)))
        self.assertFalse(ConstanciaEntrega.objects.exists())
        self.client.post(self.url_panel, {'accion': 'cambiar_estado', 'estado': 'listo_despacho'})
        # Sin firma tampoco.
        self.client.post(url_entrega, datos_entrega('Ana', rut(12000001), firma_data=''))
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, 'listo_despacho')
        # El selector no deja marcar Entregado a mano.
        self.client.post(self.url_panel, {'accion': 'cambiar_estado', 'estado': 'entregado'})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, 'listo_despacho')
        self.assertContains(self.client.get(self.url_panel), 'data-firma-entrega')
        # Con firma sí: queda entregado, con constancia y una garantía por trabajador.
        self.client.post(url_entrega, datos_entrega('Ana', rut(12000001)))
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.estado, 'entregado')
        self.assertEqual(ConstanciaEntrega.objects.get().pedido_empresa, self.pedido)
        self.assertEqual(sum(i.garantias.count() for i in self.pedido.items.all()), 2)

    def test_formulario_de_empresa_ya_no_pide_direccion(self):
        html = self.client.get('/empresas/nuevo/').content.decode()
        self.assertNotIn('direccion_despacho', html)
        self.assertIn('se retiran en Óptica Amaru', html)
