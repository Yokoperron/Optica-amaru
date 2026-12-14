import tempfile
from datetime import date

from django.contrib.auth.models import Permission, User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from opticaApp.models import (
    Cliente, Estado, Garantia, PagoSolicitud, ProductoLente, Solicitud, TipoLente,
)
from opticaApp.models_convenios import AutorizacionConvenio, Convenio, SolicitudConvenio
from opticaApp.models_empresas import sumar_meses
from opticaApp.services_convenios import registrar_entrega_convenio
from opticaApp.tests_entrega_util import datos_entrega


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(),
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class GarantiaAlEntregarTests(TestCase):
    """La garantía nace sola cuando se entrega el lente y el cliente la consulta con RUT + código de su compra."""

    def setUp(self):
        self.tipo = TipoLente.objects.create(nombre='Ópticos')
        self.producto = ProductoLente.objects.create(
            tipo_lente=self.tipo, nombre='Marco Amaru', marca='Amaru', precio=49990,
            stock=5, publicado=True, garantia_meses=12,
        )
        self.cliente = Cliente.objects.create(
            rut='16482915-4', nombre='Rosa Pérez', contacto='Correo',
            telefono='+56911112222', email='rosa@example.com', acepta_datos=True,
        )
        # en este proyecto el estado "Entregada" es el de orden 6
        for orden, nombre in enumerate(['Recibida', 'En revisión', 'En taller', 'Control', 'Lista para retiro', 'Entregada'], start=1):
            Estado.objects.create(nombre=nombre, orden=orden)
        self.entregada = Estado.objects.get(orden=6)
        self.solicitud = Solicitud.objects.create(
            folio='AMR-ABC123', cliente=self.cliente, tipo=self.tipo,
            estado=Estado.objects.filter(orden=5).first(), producto=self.producto,
            direccion='x', comuna='x', ciudad='x',
        )
        self.personal = User.objects.create_user('personal', password='x', is_staff=True)
        self.personal.user_permissions.add(
            Permission.objects.get(codename='view_solicitud'),
            Permission.objects.get(codename='change_solicitud'),
        )
        self.client.force_login(self.personal)
        self.url_detalle = reverse('detalle_solicitud', args=[self.solicitud.idSolicitud])

    def _confirmar_pago(self):
        PagoSolicitud.objects.create(solicitud=self.solicitud, monto=49990, estado='Pago confirmado')

    def _registrar_entrega(self):
        return self.client.post(
            reverse('registrar_entrega_solicitud', args=[self.solicitud.idSolicitud]), datos_entrega(),
        )

    def test_entregar_particular_crea_garantia_y_avisa_por_correo(self):
        self._confirmar_pago()
        self._registrar_entrega()
        gar = Garantia.objects.get(solicitud=self.solicitud)
        self.assertEqual(gar.meses_vigencia, 12)
        self.assertEqual(gar.titular_rut, '16482915-4')
        self.assertEqual(len(mail.outbox), 1)
        cuerpo = mail.outbox[0].body
        self.assertIn('AMR-ABC123', cuerpo)           # el código de su compra
        self.assertNotIn(gar.codigo, cuerpo)          # el GAR-... no se le entrega al cliente
        self.assertEqual(mail.outbox[0].to, ['rosa@example.com'])

    def test_guardar_otra_vez_no_duplica_garantia_ni_correo(self):
        self._confirmar_pago()
        self._registrar_entrega()
        self._registrar_entrega()
        self.assertEqual(Garantia.objects.filter(solicitud=self.solicitud).count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_sin_pago_confirmado_no_se_entrega_ni_hay_garantia(self):
        self._registrar_entrega()
        self.assertFalse(Garantia.objects.filter(solicitud=self.solicitud).exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_estado_anterior_a_entregada_no_crea_garantia(self):
        self._confirmar_pago()
        self.client.post(self.url_detalle, {'estado': Estado.objects.get(orden=5).pk})
        self.assertFalse(Garantia.objects.filter(solicitud=self.solicitud).exists())

    def test_lente_sin_garantia_no_crea_nada(self):
        self.producto.garantia_meses = 0
        self.producto.save()
        self._confirmar_pago()
        self._registrar_entrega()
        self.assertFalse(Garantia.objects.filter(solicitud=self.solicitud).exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_cliente_sin_correo_igual_tiene_garantia(self):
        self.cliente.email = ''
        self.cliente.save()
        self._confirmar_pago()
        self._registrar_entrega()
        self.assertTrue(Garantia.objects.filter(solicitud=self.solicitud).exists())
        self.assertEqual(len(mail.outbox), 0)

    # ---------------- convenios ----------------
    def _solicitud_convenio_lista(self):
        convenio = Convenio.objects.create(
            nombre='Convenio Norte', slug='norte', institucion='Sindicato Norte',
            descripcion='x', beneficios='x', activo=True, max_cuotas=6,
        )
        sc = SolicitudConvenio.objects.create(
            convenio=convenio, cliente=self.cliente, producto=self.producto,
            estado='lista_retiro', estado_acreditacion='beneficio_autorizado',
            monto_total=49990, num_cuotas=3,
        )
        AutorizacionConvenio.objects.create(
            solicitud=sc, beneficiario=self.cliente, convenio=convenio,
        )
        return sc

    def test_retiro_de_convenio_crea_garantia_y_un_solo_correo(self):
        sc = self._solicitud_convenio_lista()
        registrar_entrega_convenio(sc, usuario=self.personal)
        gar = Garantia.objects.get(solicitud_convenio=sc)
        self.assertEqual(gar.empresa_nombre, 'Sindicato Norte')
        self.assertEqual(len(mail.outbox), 1)
        cuerpo = mail.outbox[0].body
        self.assertIn('TU GARANTÍA YA ESTÁ ACTIVA', cuerpo)
        self.assertIn(sc.codigo, cuerpo)
        self.assertNotIn(gar.codigo, cuerpo)

    # ---------------- consulta del cliente ----------------
    def _entregar_particular(self):
        self._confirmar_pago()
        self._registrar_entrega()
        self.client.logout()
        return Garantia.objects.get(solicitud=self.solicitud)

    def test_consulta_con_codigo_de_solicitud_y_rut(self):
        gar = self._entregar_particular()
        r = self.client.get(reverse('garantias_publico'), {'codigo': 'amr-abc123', 'rut': '16.482.915-4'})
        self.assertContains(r, 'Marco Amaru')
        self.assertContains(r, 'Reclamar garantía')
        self.assertContains(r, gar.fecha_vencimiento.strftime('%d/%m/%Y'))

    def test_consulta_con_codigo_de_convenio_y_rut(self):
        sc = self._solicitud_convenio_lista()
        registrar_entrega_convenio(sc, usuario=self.personal)
        self.client.logout()
        r = self.client.get(reverse('garantias_publico'), {'codigo': sc.codigo, 'rut': '16482915-4'})
        self.assertContains(r, 'Marco Amaru')
        self.assertContains(r, 'Sindicato Norte')

    def test_rut_ajeno_no_ve_la_garantia(self):
        self._entregar_particular()
        r = self.client.get(reverse('garantias_publico'), {'codigo': 'AMR-ABC123', 'rut': '11.111.111-1'})
        self.assertNotContains(r, 'Marco Amaru')
        self.assertContains(r, 'No encontramos')

    def test_solo_el_codigo_no_muestra_nada_y_pide_el_rut(self):
        self._entregar_particular()
        r = self.client.get(reverse('garantias_publico'), {'codigo': 'AMR-ABC123'})
        self.assertNotContains(r, 'Marco Amaru')
        self.assertContains(r, 'escribe el código de tu solicitud y tu RUT')
        self.assertNotContains(r, 'No encontramos')

    def test_compra_sin_entregar_explica_que_la_garantia_se_activa_al_retirar(self):
        r = self.client.get(reverse('garantias_publico'), {'codigo': 'AMR-ABC123', 'rut': '16482915-4'})
        self.assertContains(r, 'todavía no está activa')
        self.assertNotContains(r, 'Reclamar garantía')

    def test_reclamo_llega_con_correo_y_telefono_ya_escritos(self):
        gar = self._entregar_particular()
        self.client.get(reverse('garantias_publico'), {'codigo': 'AMR-ABC123', 'rut': '16482915-4'})
        r = self.client.get(reverse('solicitar_reclamo_garantia', args=[gar.codigo]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'rosa@example.com')
        self.assertContains(r, '+56911112222')

    def test_no_se_puede_reclamar_sin_consultar_primero(self):
        gar = self._entregar_particular()
        r = self.client.get(reverse('solicitar_reclamo_garantia', args=[gar.codigo]))
        self.assertRedirects(r, reverse('garantias_publico'))

    def test_vencimiento_con_meses_de_calendario(self):
        self.assertEqual(sumar_meses(date(2026, 12, 12), 12), date(2027, 12, 12))
        self.assertEqual(sumar_meses(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(sumar_meses(date(2026, 8, 31), 6), date(2027, 2, 28))
