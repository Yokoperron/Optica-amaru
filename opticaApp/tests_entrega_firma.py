import tempfile

from django.contrib.auth.models import Permission, User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from opticaApp.models import (
    Cliente, ConstanciaEntrega, Estado, Garantia, PagoSolicitud, ProductoLente, Solicitud, TipoLente,
)
from opticaApp.models_convenios import AutorizacionConvenio, Convenio, SolicitudConvenio
from opticaApp.tests_convenios_cuotas import firma_png
from opticaApp.tests_entrega_util import datos_entrega

ALMACENAMIENTO = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(), STORAGES=ALMACENAMIENTO,
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class FirmaDeEntregaParticularTests(TestCase):
    def setUp(self):
        tipo = TipoLente.objects.create(nombre='Ópticos')
        producto = ProductoLente.objects.create(tipo_lente=tipo, nombre='Marco', marca='M', precio=49990,
                                                stock=5, publicado=True, garantia_meses=12)
        cliente = Cliente.objects.create(rut='16482915-4', nombre='Rosa Pérez', contacto='Correo',
                                         telefono='+56911112222', email='rosa@example.com', acepta_datos=True)
        for orden, nombre in enumerate(['Recibida', 'En revisión', 'En taller', 'Control', 'Lista para retiro', 'Entregada'], 1):
            Estado.objects.create(nombre=nombre, orden=orden)
        self.solicitud = Solicitud.objects.create(folio='AMR-ABC123', cliente=cliente, tipo=tipo,
                                                  estado=Estado.objects.get(orden=5), producto=producto)
        PagoSolicitud.objects.create(solicitud=self.solicitud, monto=49990, estado='Pago confirmado')
        u = User.objects.create_user('personal', password='x', is_staff=True)
        u.user_permissions.add(Permission.objects.get(codename='view_solicitud'),
                               Permission.objects.get(codename='change_solicitud'))
        self.client.force_login(u)
        self.url = reverse('registrar_entrega_solicitud', args=[self.solicitud.idSolicitud])
        self.url_detalle = reverse('detalle_solicitud', args=[self.solicitud.idSolicitud])

    def _sigue_en_lista(self):
        self.solicitud.refresh_from_db()
        return self.solicitud.estado.orden == 5 and not ConstanciaEntrega.objects.exists()

    def test_entrega_correcta_guarda_firma_cambia_estado_y_crea_garantia(self):
        r = self.client.post(self.url, datos_entrega())
        self.assertRedirects(r, self.url_detalle)
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.estado.orden, 6)
        c = ConstanciaEntrega.objects.get()
        self.assertEqual((c.receptor_nombre, c.receptor_rut), ('Rosa Pérez', '16482915-4'))
        self.assertTrue(c.firma.name)
        self.assertEqual(c.registrado_por.username, 'personal')
        self.assertTrue(Garantia.objects.filter(solicitud=self.solicitud).exists())
        self.assertIn('Rosa Pérez', self.client.get(self.url_detalle).content.decode())

    def test_sin_firma_no_se_entrega(self):
        self.client.post(self.url, datos_entrega(firma_data=''))
        self.assertTrue(self._sigue_en_lista())

    def test_firma_en_blanco_no_se_acepta(self):
        self.client.post(self.url, datos_entrega(firma_data=firma_png(dibujada=False)))
        self.assertTrue(self._sigue_en_lista())

    def test_rut_invalido_o_sin_nombre_no_se_entrega(self):
        self.client.post(self.url, datos_entrega(rut='11.111.111-9'))
        self.client.post(self.url, datos_entrega(nombre=''))
        self.assertTrue(self._sigue_en_lista())

    def test_solo_se_entrega_desde_lista_para_retiro_y_con_pago(self):
        PagoSolicitud.objects.all().update(estado='Rechazado')
        self.client.post(self.url, datos_entrega())
        self.assertTrue(self._sigue_en_lista())
        PagoSolicitud.objects.all().update(estado='Pago confirmado')
        self.solicitud.estado = Estado.objects.get(orden=3)
        self.solicitud.save()
        self.client.post(self.url, datos_entrega())
        self.assertFalse(ConstanciaEntrega.objects.exists())

    def test_no_se_puede_marcar_entregada_sin_firma_desde_el_selector(self):
        self.client.post(self.url_detalle, {'estado': Estado.objects.get(orden=6).pk})
        self.assertTrue(self._sigue_en_lista())
        self.assertFalse(Garantia.objects.exists())

    def test_sin_sesion_o_sin_permiso_no_entrega(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url, datos_entrega()).status_code, 302)
        u = User.objects.create_user('lector', password='x', is_staff=True)
        u.user_permissions.add(Permission.objects.get(codename='view_solicitud'))
        self.client.force_login(u)
        self.assertEqual(self.client.post(self.url, datos_entrega()).status_code, 403)
        self.assertTrue(self._sigue_en_lista())

    def test_pantalla_muestra_el_recuadro_de_firma_en_lista_para_retiro(self):
        html = self.client.get(self.url_detalle).content.decode()
        self.assertIn('data-firma-entrega', html)
        self.assertIn('Registrar entrega de los lentes', html)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(), STORAGES=ALMACENAMIENTO,
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class FirmaDeEntregaConvenioTests(TestCase):
    def setUp(self):
        tipo = TipoLente.objects.create(nombre='Ópticos')
        producto = ProductoLente.objects.create(tipo_lente=tipo, nombre='Marco', marca='M', precio=49990, stock=5, publicado=True)
        cliente = Cliente.objects.create(rut='16482915-4', nombre='Rosa Pérez', contacto='Correo',
                                         telefono='+56911112222', email='rosa@example.com', acepta_datos=True)
        convenio = Convenio.objects.create(nombre='Norte', slug='norte', institucion='Sindicato', descripcion='x',
                                           beneficios='x', activo=True, max_cuotas=6)
        self.sc = SolicitudConvenio.objects.create(convenio=convenio, cliente=cliente, producto=producto,
                                                   estado='lista_retiro', estado_acreditacion='beneficio_autorizado',
                                                   monto_total=49990, num_cuotas=3)
        self.aut = AutorizacionConvenio.objects.create(solicitud=self.sc, beneficiario=cliente, convenio=convenio)
        self.admin = User.objects.create_superuser('gerente', 'g@x.cl', 'x')
        self.client.force_login(self.admin)
        self.url = reverse('panel_convenios_verificar_qr', args=[self.aut.qr_token])

    def test_sin_firma_no_se_registra_la_entrega(self):
        self.client.post(self.url, datos_entrega(firma_data=''))
        self.sc.refresh_from_db()
        self.assertEqual(self.sc.estado, 'lista_retiro')
        self.assertFalse(ConstanciaEntrega.objects.exists())

    def test_con_firma_se_entrega_y_queda_la_constancia(self):
        self.client.post(self.url, datos_entrega('Carlos Rojas', '16482915-4'))
        self.sc.refresh_from_db()
        self.assertEqual(self.sc.estado, 'entregada')
        c = ConstanciaEntrega.objects.get()
        self.assertEqual(c.solicitud_convenio, self.sc)
        self.assertEqual(c.receptor_nombre, 'Carlos Rojas')
        self.assertIn('Carlos Rojas', self.client.get(self.url).content.decode())

    def test_pantalla_qr_muestra_el_recuadro_de_firma(self):
        self.assertIn('data-firma-entrega', self.client.get(self.url).content.decode())
