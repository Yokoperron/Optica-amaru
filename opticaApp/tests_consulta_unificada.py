from django.test import TestCase
from django.urls import reverse

from opticaApp.models import Cliente, Estado, PedidoEmpresarial, ProductoLente, Solicitud, TipoLente
from opticaApp.models_convenios import Convenio, SolicitudConvenio


class ConsultaUnicaTests(TestCase):
    """"Consultar estado" sirve para los tres tipos: AMR (lentes), CNV (convenio) y EMP (empresa)."""

    def setUp(self):
        tipo = TipoLente.objects.create(nombre='Ópticos')
        producto = ProductoLente.objects.create(tipo_lente=tipo, nombre='Marco', marca='M', precio=49990, stock=5, publicado=True)
        self.cliente = Cliente.objects.create(rut='16482915-4', nombre='Rosa Pérez', contacto='Correo',
                                              telefono='+56911112222', email='rosa@example.com', acepta_datos=True)
        Estado.objects.create(nombre='Recibida', orden=1)
        self.sol = Solicitud.objects.create(folio='AMR-ABC123', cliente=self.cliente, tipo=tipo,
                                            estado=Estado.objects.get(orden=1), producto=producto)
        convenio = Convenio.objects.create(nombre='Norte', slug='norte', institucion='Sindicato', descripcion='x',
                                           beneficios='x', activo=True, max_cuotas=6)
        self.conv = SolicitudConvenio.objects.create(convenio=convenio, cliente=self.cliente, producto=producto,
                                                     monto_total=49990, num_cuotas=3)
        self.emp = PedidoEmpresarial.objects.create(empresa_nombre='Minera SpA', empresa_rut='76123456-0',
                                                    contacto_nombre='Ana', contacto_correo='a@m.cl', contacto_telefono='1')
        self.url = reverse('consultar_estado')

    def test_codigo_de_lentes_sigue_funcionando(self):
        r = self.client.post(self.url, {'rut': '16.482.915-4', 'folio': 'amr-abc123'})
        self.assertContains(r, 'Hola, Rosa Pérez')

    def test_codigo_de_convenio_lleva_al_seguimiento_del_convenio(self):
        r = self.client.post(self.url, {'rut': '16.482.915-4', 'folio': self.conv.codigo.lower()})
        self.assertRedirects(r, reverse('detalle_beneficiario_convenio', args=[self.conv.codigo]))

    def test_codigo_de_empresa_lleva_al_seguimiento_del_pedido(self):
        r = self.client.post(self.url, {'rut': '76.123.456-0', 'folio': self.emp.codigo.lower()})
        self.assertRedirects(r, reverse('detalle_pedido_empresa', args=[self.emp.codigo]))

    def test_rut_equivocado_no_deja_ver_nada_en_ninguno(self):
        for codigo in (self.sol.folio, self.conv.codigo, self.emp.codigo):
            r = self.client.post(self.url, {'rut': '11.111.111-1', 'folio': codigo})
            self.assertEqual(r.status_code, 200, codigo)
            self.assertContains(r, 'No encontramos una solicitud con esos datos')

    def test_el_rut_de_otra_empresa_no_sirve_para_un_pedido_empresarial(self):
        r = self.client.post(self.url, {'rut': '16.482.915-4', 'folio': self.emp.codigo})
        self.assertContains(r, 'No encontramos una solicitud con esos datos')
        # y el pedido no queda abierto por haberlo intentado
        self.assertEqual(self.client.get(reverse('detalle_pedido_empresa', args=[self.emp.codigo])).status_code, 302)

    def test_codigo_inexistente_da_el_mismo_aviso(self):
        for codigo in ('CNV-NOEXIS', 'EMP-NOEXIS', 'AMR-NOEXIS', 'XXX-123'):
            r = self.client.post(self.url, {'rut': '16.482.915-4', 'folio': codigo})
            self.assertContains(r, 'No encontramos una solicitud con esos datos')

    def test_la_pantalla_explica_los_tres_prefijos(self):
        html = self.client.get(self.url).content.decode()
        for prefijo in ('AMR', 'CNV', 'EMP'):
            self.assertIn(prefijo, html)
