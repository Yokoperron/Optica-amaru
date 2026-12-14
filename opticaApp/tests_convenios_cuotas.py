import base64
import io
import random
import tempfile

from django.contrib.auth.models import Group, User
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image, ImageDraw

from opticaApp.forms_convenios import ConvenioAdminForm
from opticaApp.models import Cliente, ProductoLente, TipoLente
from opticaApp.models_convenios import (
    BeneficiarioPadronConvenio,
    ContactoVerificadorConvenio,
    Convenio,
    SolicitudConvenio,
    VerificacionExternaConvenio,
)
from opticaApp.services_convenios import generar_y_enviar_verificacion_externa


def firma_png(dibujada=True):
    """Imagen como la que genera el recuadro de firma del navegador."""
    img = Image.new('RGBA', (680, 200), (255, 255, 255, 0))
    if dibujada:
        d = ImageDraw.Draw(img)
        azar = random.Random(7)
        x, y = 40, 100
        for _ in range(120):
            nx, ny = x + azar.randint(2, 9), y + azar.randint(-18, 18)
            d.line([(x, y), (nx, ny)], fill=(15, 27, 51, 255), width=3)
            x, y = nx, max(20, min(180, ny))
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(),
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class ConveniosCuotasTests(TestCase):
    def setUp(self):
        call_command('crear_roles')
        self.producto = ProductoLente.objects.create(
            nombre='Marco Prueba', marca='Amaru', precio=49990, stock=5, publicado=True,
        )
        self.convenio = Convenio.objects.create(
            nombre='Convenio Sindicato Prueba', slug='sindicato-prueba', institucion='Sindicato Prueba',
            descripcion='Pago en cuotas por planilla.', beneficios='Descuento por planilla.',
            metodo_validacion='enlace_externo', requiere_aprobacion_interna=False,
            dias_vigencia_verificacion=5, max_solicitudes_por_beneficiario=3, activo=True,
            max_cuotas=6,
        )
        self.contacto = ContactoVerificadorConvenio.objects.create(
            convenio=self.convenio, nombre='Tesorera Prueba', correo='tesoreria@prueba.cl',
            empresa='Sindicato Prueba', cargo='Tesorera', activo=True,
        )
        self.url = reverse('solicitar_convenio', args=[self.convenio.slug])
        self.url_producto = reverse('solicitar_convenio_producto', args=[self.convenio.slug, self.producto.pk])

    def datos(self, **extra):
        base = {
            'rut': '11.111.111-1', 'nombre': 'Persona de Prueba', 'contacto': 'Correo',
            'telefono': '', 'email': 'prueba@example.com', 'producto': self.producto.pk,
            'acepta_datos': 'on', 'num_cuotas': 4, 'firma_data': firma_png(),
            'acepta_descuento': 'on',
        }
        base.update(extra)
        return base

    # ---------- solicitud del socio ----------
    def test_formulario_muestra_cuotas_y_firma(self):
        resp = self.client.get(self.url_producto)
        self.assertContains(resp, 'Pago por planilla en cuotas')
        self.assertContains(resp, 'lienzo-firma')
        self.assertContains(resp, '6 cuotas')
        self.assertNotContains(resp, '7 cuotas')

    def test_solicitud_valida_guarda_monto_cuotas_y_firma(self):
        resp = self.client.post(self.url, self.datos())
        self.assertEqual(resp.status_code, 302)
        s = SolicitudConvenio.objects.get()
        self.assertEqual(s.monto_total, 49990)          # sale del catálogo
        self.assertEqual(s.num_cuotas, 4)
        self.assertEqual(s.valor_cuota, 12498)          # 49.990 / 4 redondeado hacia arriba
        self.assertTrue(s.firma_socio.name.endswith('.png'))
        self.assertIsNotNone(s.fecha_firma)
        self.assertIn('Persona de Prueba', s.texto_declaracion)
        self.assertIn('$49.990', s.texto_declaracion)
        self.assertIn('4 cuotas de $12.498', s.texto_declaracion)

    def test_el_monto_enviado_por_el_navegador_se_ignora(self):
        self.client.post(self.url, self.datos(monto_total=1))
        self.assertEqual(SolicitudConvenio.objects.get().monto_total, 49990)

    def test_rechaza_sin_firma_o_con_firma_en_blanco(self):
        for firma in ('', firma_png(dibujada=False), 'data:image/png;base64,no-es-base64!!', 'hola'):
            resp = self.client.post(self.url, self.datos(firma_data=firma))
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, 'Falta tu firma')
        self.assertEqual(SolicitudConvenio.objects.count(), 0)

    def test_rechaza_sin_aceptar_descuento_o_cuotas_invalidas(self):
        datos = self.datos()
        del datos['acepta_descuento']
        self.assertContains(self.client.post(self.url, datos), 'aceptar la autorización de descuento')
        self.assertContains(self.client.post(self.url, self.datos(num_cuotas=7)), 'hasta 6 cuotas')
        self.assertContains(self.client.post(self.url, self.datos(num_cuotas='')), 'Elige en cuántas cuotas')
        self.assertEqual(SolicitudConvenio.objects.count(), 0)

    def test_exige_producto_de_catalogo(self):
        resp = self.client.post(self.url, self.datos(producto='', marco_personalizado='Marco que vi en otra tienda'))
        self.assertContains(resp, 'elegir un producto del catálogo')
        self.assertEqual(SolicitudConvenio.objects.count(), 0)

    def test_con_un_maximo_de_una_cuota_se_descuenta_el_total_de_una_vez(self):
        self.convenio.max_cuotas = 1
        self.convenio.save()
        self.assertNotContains(self.client.get(self.url_producto), '2 cuotas')
        self.assertContains(self.client.post(self.url, self.datos(num_cuotas=2)), 'hasta 1 cuota')
        self.assertEqual(self.client.post(self.url, self.datos(num_cuotas=1)).status_code, 302)
        s = SolicitudConvenio.objects.get()
        self.assertEqual((s.num_cuotas, s.valor_cuota), (1, 49990))

    # ---------- autorización de la institución ----------
    def crear_solicitud(self):
        self.client.post(self.url, self.datos())
        return SolicitudConvenio.objects.get()

    def token_del_correo(self):
        cuerpo = [m for m in mail.outbox if 'tesoreria@prueba.cl' in m.to][-1].body
        linea = [l for l in cuerpo.splitlines() if '/convenios/verificar/' in l][0]
        return linea.strip().rstrip('/').split('/')[-1]

    def test_correo_y_pantalla_del_verificador_muestran_monto_y_cuotas(self):
        s = self.crear_solicitud()
        cuerpo = [m for m in mail.outbox if 'tesoreria@prueba.cl' in m.to][-1].body
        self.assertIn('$49.990 en 4 cuotas de $12.498', cuerpo)
        resp = self.client.get(reverse('verificacion_externa_responder', args=[self.token_del_correo()]))
        self.assertContains(resp, 'Descuento por planilla que se solicita autorizar')
        self.assertContains(resp, '49.990')
        self.assertContains(resp, '12.498')
        self.assertContains(resp, 'nombre_firmante')

    def test_confirmar_sin_nombre_y_cargo_no_gasta_el_enlace(self):
        s = self.crear_solicitud()
        url = reverse('verificacion_externa_responder', args=[self.token_del_correo()])
        resp = self.client.post(url, {'decision': 'confirmada', 'nombre_firmante': '', 'cargo_firmante': ''})
        self.assertEqual(resp.status_code, 400)
        self.assertContains(resp, 'debes indicar tu nombre y tu cargo', status_code=400)
        v = VerificacionExternaConvenio.objects.get()
        self.assertTrue(v.es_respondible)
        s.refresh_from_db()
        self.assertEqual(s.estado, 'verificacion_enviada')

    def test_confirmar_con_nombre_y_cargo_autoriza_el_descuento(self):
        s = self.crear_solicitud()
        url = reverse('verificacion_externa_responder', args=[self.token_del_correo()])
        resp = self.client.post(url, {
            'decision': 'confirmada', 'nombre_firmante': 'Tesorera Prueba', 'cargo_firmante': 'Tesorera del sindicato',
        })
        self.assertEqual(resp.status_code, 200)
        v = VerificacionExternaConvenio.objects.get()
        self.assertTrue(v.autorizo_descuento)
        self.assertEqual((v.nombre_firmante, v.cargo_firmante), ('Tesorera Prueba', 'Tesorera del sindicato'))
        s.refresh_from_db()
        self.assertEqual(s.estado, 'autorizada')
        self.assertIn('Descuento por planilla autorizado por Tesorera Prueba', s.motivo_acreditacion)

    def test_rechazar_no_pide_nombre_ni_cargo(self):
        s = self.crear_solicitud()
        url = reverse('verificacion_externa_responder', args=[self.token_del_correo()])
        resp = self.client.post(url, {'decision': 'rechazada', 'comentario': 'No es socio'})
        self.assertEqual(resp.status_code, 200)
        s.refresh_from_db()
        self.assertEqual(s.estado, 'rechazada')
        self.assertFalse(VerificacionExternaConvenio.objects.get().autorizo_descuento)

    def test_padron_interno_no_salta_la_autorizacion_del_sindicato(self):
        self.convenio.metodo_validacion = 'padron_y_enlace'
        self.convenio.save()
        BeneficiarioPadronConvenio.objects.create(
            convenio=self.convenio, rut='11.111.111-1', nombre_completo='Persona de Prueba', activo=True,
        )
        s = self.crear_solicitud()
        self.assertEqual(s.estado, 'verificacion_enviada')
        self.assertEqual(VerificacionExternaConvenio.objects.count(), 1)

    # ---------- panel del personal y configuración ----------
    def test_panel_muestra_firma_cuotas_y_autorizacion(self):
        s = self.crear_solicitud()
        v, raw, _ = generar_y_enviar_verificacion_externa(s, contacto_verificador=self.contacto)
        self.client.post(reverse('verificacion_externa_responder', args=[raw]), {
            'decision': 'confirmada', 'nombre_firmante': 'Tesorera Prueba', 'cargo_firmante': 'Tesorera',
        })
        admin = User.objects.create_user('admin_prueba', 'a@amaru.cl', 'pass1234', is_staff=True)
        admin.groups.add(Group.objects.get(name='Administradora'))
        self.client.force_login(admin)
        resp = self.client.get(reverse('panel_convenio_solicitud_detalle', args=[s.pk]))
        self.assertContains(resp, 'Pago por planilla en cuotas')
        self.assertContains(resp, '4 de $12.498')
        self.assertContains(resp, 'Autorizado por')
        self.assertContains(resp, 'Tesorera Prueba')
        self.assertContains(resp, 'Firma del socio')
        self.assertContains(resp, s.firma_socio.url)

    def test_empresaria_puede_cambiar_maximo_de_cuotas(self):
        admin = User.objects.create_user('admin_prueba', 'a@amaru.cl', 'pass1234', is_staff=True)
        admin.groups.add(Group.objects.get(name='Administradora'))
        self.client.force_login(admin)
        url = reverse('panel_convenio_editar', args=[self.convenio.idConvenio])
        self.assertContains(self.client.get(url), 'Máximo de cuotas')

        def datos_convenio(**extra):
            d = {
                'nombre': self.convenio.nombre, 'slug': self.convenio.slug, 'institucion': 'Sindicato Prueba',
                'descripcion': 'x', 'beneficios': 'x', 'metodo_validacion': 'enlace_externo',
                'dias_vigencia_verificacion': 5, 'max_solicitudes_por_beneficiario': 3,
                'vigencia_autorizacion_dias': 30, 'activo': 'on', 'max_cuotas': 10,
            }
            d.update(extra)
            return d

        self.assertEqual(self.client.post(url, datos_convenio()).status_code, 302)
        self.convenio.refresh_from_db()
        self.assertEqual(self.convenio.max_cuotas, 10)
        self.assertContains(self.client.get(self.url_producto), '10 cuotas')

        for malo in (0, 30):
            self.assertEqual(self.client.post(url, datos_convenio(max_cuotas=malo)).status_code, 200)
        self.convenio.refresh_from_db()
        self.assertEqual(self.convenio.max_cuotas, 10)

    def test_no_se_ofrece_la_revision_solo_interna(self):
        # La institución siempre debe autorizar el descuento por planilla.
        self.assertNotIn('revision_interna', [c[0] for c in ConvenioAdminForm().fields['metodo_validacion'].choices])
        form = ConvenioAdminForm(data={
            'nombre': 'X', 'slug': 'x', 'descripcion': 'x', 'beneficios': 'x',
            'metodo_validacion': 'revision_interna', 'dias_vigencia_verificacion': 5,
            'max_solicitudes_por_beneficiario': 1, 'vigencia_autorizacion_dias': 30,
            'max_cuotas': 6, 'activo': 'on',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('metodo_validacion', form.errors)
