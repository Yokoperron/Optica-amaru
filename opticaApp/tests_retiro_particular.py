import tempfile
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings

from .models import Cliente, Estado, PagoSolicitud, ProductoLente, Solicitud, TipoLente
from .tests_empresas_flujo import rut


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(), EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', EMAIL_HOST='localhost')
class RetiroParticularTests(TestCase):
    def setUp(self):
        self.tipo = TipoLente.objects.create(nombre='Lentes ópticos')
        self.prod = ProductoLente.objects.create(tipo_lente=self.tipo, nombre='Marco clásico', marca='M', precio=49990, stock=5, publicado=True)
        self.estados = {o: Estado.objects.create(orden=o, nombre=n) for o, n in
                        enumerate(['Recibida', 'En revisión', 'En taller', 'Control de calidad', 'Lista para retiro', 'Entregada'], 1)}
        self.cli = Cliente.objects.create(rut=rut(16482915), nombre='Rosa Pérez', contacto='Correo', telefono='', email='rosa@example.com', acepta_datos=True)
        self.sol = Solicitud.objects.create(folio='AMR-RET001', cliente=self.cli, tipo=self.tipo, estado=self.estados[1],
                                            producto=self.prod, direccion='', comuna='', ciudad='')
        PagoSolicitud.objects.create(solicitud=self.sol, monto=49990, estado='Pago confirmado')
        self.g = User.objects.create_superuser('g', 'g@x.cl', 'x')
        self.client.force_login(self.g)

    def cambiar(self, orden):
        return self.client.post(f'/panel/{self.sol.pk}/', {'estado': self.estados[orden].pk})

    def test_formulario_ya_no_pide_direccion_y_avisa_retiro_en_la_optica(self):
        self.client.logout()
        html = self.client.get(f'/solicitar/{self.prod.pk}/').content.decode()
        self.assertNotIn('name="direccion"', html)
        self.assertNotIn('name="comuna"', html)
        self.assertIn('Retiras tus lentes en Óptica Amaru', html)

    def test_solicitud_nueva_se_crea_sin_direccion(self):
        self.client.logout()
        r = self.client.post(f'/solicitar/{self.prod.pk}/', dict(
            rut=rut(11111111), nombre='Pedro', contacto='Correo', telefono='', email='p@x.cl',
            tipo=self.tipo.pk, sin_receta='on', acepta_datos='on'))
        self.assertEqual(r.status_code, 302)
        s = Solicitud.objects.exclude(pk=self.sol.pk).get()
        self.assertEqual((s.direccion, s.comuna, s.ciudad), ('', '', ''))

    def test_correo_al_pasar_a_lista_para_retiro_una_sola_vez(self):
        self.cambiar(5)
        self.assertEqual(len(mail.outbox), 1)
        m = mail.outbox[0]
        self.assertEqual(m.to, ['rosa@example.com'])
        self.assertIn('AMR-RET001', m.body)
        self.assertIn('cédula', m.body)
        self.cambiar(5)                       # guardar de nuevo sin cambiar: no repite el correo
        self.assertEqual(len(mail.outbox), 1)

    def test_otros_estados_no_envian_correo_de_retiro(self):
        for orden in (2, 3, 4):
            self.cambiar(orden)
        self.assertEqual(len(mail.outbox), 0)

    def test_detalle_del_panel_indica_retiro_en_optica(self):
        html = self.client.get(f'/panel/{self.sol.pk}/').content.decode()
        self.assertIn('Retiro en la óptica', html)
