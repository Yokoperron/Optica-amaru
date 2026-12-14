import tempfile

from django.test import TestCase, override_settings
from django.urls import reverse

from opticaApp.models import ProductoLente, TipoLente
from opticaApp.models_convenios import Convenio, ContactoVerificadorConvenio, SolicitudConvenio
from opticaApp.tests_convenios_cuotas import firma_png


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(),
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class ConvenioEligeLenteEnCatalogoTests(TestCase):
    """En convenios, igual que en particulares: primero se elige el lente en el catálogo."""

    def setUp(self):
        self.seguridad = TipoLente.objects.create(nombre='Lentes de seguridad')
        self.optico = TipoLente.objects.create(nombre='Lentes ópticos')
        self.lente_seg = ProductoLente.objects.create(
            tipo_lente=self.seguridad, nombre='Lente Seguridad Norte', marca='Amaru',
            precio=35000, stock=5, publicado=True)
        self.lente_opt = ProductoLente.objects.create(
            tipo_lente=self.optico, nombre='Marco Óptico', marca='Amaru',
            precio=49990, stock=5, publicado=True)
        self.convenio = Convenio.objects.create(
            nombre='Convenio Minera', slug='minera', institucion='Sindicato Minera',
            descripcion='x', beneficios='x', metodo_validacion='enlace_externo', max_cuotas=6, activo=True)
        ContactoVerificadorConvenio.objects.create(
            convenio=self.convenio, nombre='Tesorera', correo='tesoreria@prueba.cl',
            empresa='Sindicato Minera', cargo='Tesorera', activo=True)
        self.url_catalogo = reverse('catalogo')

    def _link_producto_convenio(self, lente):
        return reverse('solicitar_convenio_producto', args=[self.convenio.slug, lente.pk])

    def test_formulario_del_convenio_ofrece_los_tratamientos(self):
        resp = self.client.get(self._link_producto_convenio(self.lente_opt))
        for texto in ('Fotocromático', 'Antirreflejo', 'Polarizado', 'Resistente a rayaduras'):
            self.assertContains(resp, texto)

    def test_la_pagina_de_convenios_lleva_al_catalogo(self):
        resp = self.client.get(reverse('convenios_publico'))
        self.assertContains(resp, f"{self.url_catalogo}?convenio=minera")
        self.assertContains(resp, 'Elegir mi lente')

    def test_catalogo_en_modo_convenio_enlaza_al_formulario_del_convenio(self):
        resp = self.client.get(self.url_catalogo, {'convenio': 'minera'})
        self.assertContains(resp, 'Estás eligiendo tu lente para el convenio')
        self.assertContains(resp, self._link_producto_convenio(self.lente_seg))
        self.assertNotContains(resp, 'href="%s"' % reverse('solicitar_producto', args=[self.lente_seg.pk]))
        self.assertNotContains(resp, 'Pedir para empresa')

    def test_las_categorias_del_catalogo_conservan_el_modo_convenio(self):
        resp = self.client.get(self.url_catalogo, {'convenio': 'minera'})
        url_categoria = reverse('catalogo_por_tipo', args=[self.seguridad.slug])
        self.assertContains(resp, f'{url_categoria}?convenio=minera')
        resp = self.client.get(url_categoria, {'convenio': 'minera'})
        self.assertContains(resp, self._link_producto_convenio(self.lente_seg))
        self.assertNotContains(resp, 'Marco Óptico')

    def test_el_modo_convenio_no_se_queda_pegado_en_la_sesion(self):
        self.client.get(self.url_catalogo, {'convenio': 'minera'})
        resp = self.client.get(self.url_catalogo)   # como si entrara por el menú
        self.assertNotContains(resp, 'Estás eligiendo tu lente')
        self.assertContains(resp, 'href="%s"' % reverse('solicitar_producto', args=[self.lente_seg.pk]))
        self.assertContains(resp, 'Pedir para empresa')

    def test_lentes_de_seguridad_aparece_como_categoria(self):
        resp = self.client.get(self.url_catalogo, {'convenio': 'minera'})
        self.assertContains(resp, 'Lentes de seguridad')

    def test_salir_del_convenio_vuelve_al_catalogo_normal(self):
        resp = self.client.get(self.url_catalogo, {'convenio': 'minera'})
        self.assertContains(resp, f'href="{self.url_catalogo}" class="btn btn-sm btn-outline-primary">Salir')
        resp = self.client.get(self.url_catalogo)
        self.assertNotContains(resp, 'Estás eligiendo tu lente')
        self.assertContains(resp, reverse('solicitar_producto', args=[self.lente_seg.pk]))

    def test_catalogo_normal_no_cambia_para_clientes_particulares(self):
        resp = self.client.get(self.url_catalogo)
        self.assertContains(resp, reverse('solicitar_producto', args=[self.lente_seg.pk]))
        self.assertContains(resp, 'Pedir para empresa')

    def test_convenio_con_productos_permitidos_solo_muestra_esos(self):
        self.convenio.productos_permitidos.add(self.lente_seg)
        resp = self.client.get(self.url_catalogo, {'convenio': 'minera'})
        self.assertContains(resp, 'Lente Seguridad Norte')
        self.assertNotContains(resp, 'Marco Óptico')

    def test_convenio_inexistente_o_vencido_no_activa_el_modo(self):
        resp = self.client.get(self.url_catalogo, {'convenio': 'no-existe'})
        self.assertNotContains(resp, 'Estás eligiendo tu lente')
        self.convenio.activo = False
        self.convenio.save()
        resp = self.client.get(self.url_catalogo, {'convenio': 'minera'})
        self.assertNotContains(resp, 'Estás eligiendo tu lente')

    def test_formulario_sin_lente_manda_primero_al_catalogo(self):
        resp = self.client.get(reverse('solicitar_convenio', args=[self.convenio.slug]))
        self.assertRedirects(resp, f"{self.url_catalogo}?convenio=minera", fetch_redirect_response=False)

    def test_formulario_con_lente_muestra_el_lente_elegido(self):
        resp = self.client.get(self._link_producto_convenio(self.lente_seg))
        self.assertContains(resp, 'Lente que elegiste')
        self.assertContains(resp, 'Lente Seguridad Norte')
        self.assertContains(resp, 'Lentes de seguridad')
        self.assertContains(resp, 'Cambiar lente')
        self.assertContains(resp, f'type="hidden" name="producto" value="{self.lente_seg.pk}"')

    def test_lente_no_publicado_da_404(self):
        self.lente_seg.publicado = False
        self.lente_seg.save()
        resp = self.client.get(self._link_producto_convenio(self.lente_seg))
        self.assertEqual(resp.status_code, 404)

    def test_lente_fuera_de_los_permitidos_vuelve_al_catalogo(self):
        self.convenio.productos_permitidos.add(self.lente_seg)
        resp = self.client.get(self._link_producto_convenio(self.lente_opt))
        self.assertRedirects(resp, f"{self.url_catalogo}?convenio=minera", fetch_redirect_response=False)

    def test_solicitud_guarda_el_lente_y_su_tipo(self):
        resp = self.client.post(self._link_producto_convenio(self.lente_seg), {
            'rut': '11.111.111-1', 'nombre': 'Persona de Prueba', 'contacto': 'Correo',
            'telefono': '', 'email': 'prueba@example.com', 'producto': self.lente_seg.pk,
            'acepta_datos': 'on', 'num_cuotas': 2, 'firma_data': firma_png(),
            'acepta_descuento': 'on',
        })
        self.assertEqual(resp.status_code, 302)
        s = SolicitudConvenio.objects.get()
        self.assertEqual(s.producto, self.lente_seg)
        self.assertEqual(s.tipo_lente, self.seguridad)       # el tipo sale del propio lente
        self.assertEqual(s.monto_total, 35000)

    def test_si_el_formulario_vuelve_con_error_sigue_mostrando_el_lente(self):
        resp = self.client.post(self._link_producto_convenio(self.lente_seg), {
            'rut': '11.111.111-1', 'nombre': 'Persona de Prueba', 'contacto': 'Correo',
            'email': 'prueba@example.com', 'producto': self.lente_seg.pk,
            'acepta_datos': 'on', 'num_cuotas': 2,   # falta firma y autorización
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Lente que elegiste')
        self.assertContains(resp, 'Lente Seguridad Norte')
