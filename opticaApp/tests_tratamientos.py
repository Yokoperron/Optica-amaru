import tempfile
from django.test import TestCase, override_settings

from .models import Cliente, Estado, ProductoLente, Solicitud, TipoLente
from .tests_empresas_flujo import rut
from .models_empresas import PedidoEmpresarial
from .tratamientos import codigos_a_texto, texto_a_codigos


class TratamientosBaseTests(TestCase):
    def test_solo_se_guardan_opciones_validas(self):
        self.assertEqual(codigos_a_texto(['fotocromatico', 'hackeo', 'polarizado']), 'fotocromatico,polarizado')
        self.assertEqual(codigos_a_texto(None), '')
        self.assertEqual(texto_a_codigos('antirreflejo,xx'), ['antirreflejo'])


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class TratamientosFlujoTests(TestCase):
    def setUp(self):
        self.tipo = TipoLente.objects.create(nombre='Lentes ópticos')
        self.prod = ProductoLente.objects.create(tipo_lente=self.tipo, nombre='Marco', marca='M', precio=49990, stock=5, publicado=True)
        Estado.objects.create(orden=1, nombre='Recibida')

    def test_particular_guarda_tratamientos_y_los_muestra(self):
        html = self.client.get(f'/solicitar/{self.prod.pk}/').content.decode()
        for texto in ('Fotocromático', 'Antirreflejo', 'Polarizado', 'Resistente a rayaduras'):
            self.assertIn(texto, html)
        r = self.client.post(f'/solicitar/{self.prod.pk}/', dict(
            rut=rut(16482915), nombre='Rosa', contacto='Correo', telefono='', email='r@x.cl',
            direccion='Calle 1', comuna='Calama', ciudad='Calama', referencia='', tipo=self.tipo.pk,
            sin_receta='on', acepta_datos='on', filtro_azul='on', tratamientos=['fotocromatico', 'antirreflejo']))
        self.assertEqual(r.status_code, 302, r.content[-600:] if r.status_code == 200 else '')
        s = Solicitud.objects.get()
        self.assertEqual(s.tratamientos, 'fotocromatico,antirreflejo')
        self.assertEqual(s.lente_extras, ['Filtro de luz azul', 'Fotocromático (se oscurece con el sol)', 'Antirreflejo'])

    def test_empresa_por_trabajador_y_se_conservan_en_error(self):
        d = {'empresa_nombre': 'Minera', 'empresa_rut': rut(76123456), 'contacto_nombre': 'Ana', 'contacto_correo': 'a@m.cl',
             'contacto_telefono': '1', 'direccion_despacho': 'x', 'notas': '',
             'trabajador_nombre': ['A', 'B'], 'trabajador_rut': [rut(12000001), '11.111.111-9'],
             'trabajador_correo': ['', ''], 'trabajador_telefono': ['', ''], 'cargo_area': ['', ''],
             'producto_id': [str(self.prod.pk)] * 2, 'modo_receta': ['sin_receta'] * 2, 'indicaciones_opticas': ['', ''],
             'tratamientos_0': ['polarizado'], 'tratamientos_1': ['fotocromatico', 'antirreflejo']}
        r = self.client.post('/empresas/nuevo/', d)
        html = r.content.decode()
        self.assertEqual(PedidoEmpresarial.objects.count(), 0)
        self.assertIn('id="trat_1_antirreflejo"', html)
        self.assertRegex(html, r'name="tratamientos_1" value="antirreflejo"[^>]*checked')
        d['trabajador_rut'][1] = rut(12000002)
        self.client.post('/empresas/nuevo/', d)
        items = list(PedidoEmpresarial.objects.get().items.order_by('idDetalle'))
        self.assertEqual(items[0].tratamientos, 'polarizado')
        self.assertEqual(items[1].tratamientos, 'fotocromatico,antirreflejo')
        ped = PedidoEmpresarial.objects.get()
        self.assertIn('Polarizado', self.client.get(f'/empresas/pedido/{ped.codigo}/').content.decode())
