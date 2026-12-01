import tempfile

from django.contrib.auth.models import Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from opticaApp.models import (
    DetallePedidoEmpresa,
    Garantia,
    PedidoEmpresarial,
    ProductoLente,
    ReclamoGarantia,
    TipoLente,
)


class CatalogoSeparadoTests(TestCase):
    def setUp(self):
        self.tipo_seguridad = TipoLente.objects.create(nombre='Lentes de Seguridad')
        self.tipo_lectura = TipoLente.objects.create(nombre='Lentes de Lectura')
        self.lente_seg = ProductoLente.objects.create(
            tipo_lente=self.tipo_seguridad,
            nombre='ProSafe X1',
            marca='AmaruPro',
            precio=35000,
            stock=10,
            garantia_meses=12,
            publicado=True,
        )
        self.lente_lec = ProductoLente.objects.create(
            tipo_lente=self.tipo_lectura,
            nombre='Lectura Classic',
            marca='Amaru',
            precio=25000,
            stock=5,
            garantia_meses=6,
            publicado=True,
        )

    def test_slug_autogenerado_y_catalogos_separados(self):
        self.assertEqual(self.tipo_seguridad.slug, 'lentes-de-seguridad')
        self.assertEqual(self.tipo_lectura.slug, 'lentes-de-lectura')

        resp_seg = self.client.get(reverse('catalogo_por_tipo', args=[self.tipo_seguridad.slug]))
        self.assertEqual(resp_seg.status_code, 200)
        self.assertContains(resp_seg, 'ProSafe X1')
        self.assertNotContains(resp_seg, 'Lectura Classic')

        resp_lec = self.client.get(reverse('catalogo_por_tipo', args=[self.tipo_lectura.slug]))
        self.assertEqual(resp_lec.status_code, 200)
        self.assertContains(resp_lec, 'Lectura Classic')
        self.assertNotContains(resp_lec, 'ProSafe X1')


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(),
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class EmpresasYGarantiasTests(TestCase):
    def setUp(self):
        self.tipo_seguridad = TipoLente.objects.create(nombre='Seguridad Industrial')
        self.producto = ProductoLente.objects.create(
            tipo_lente=self.tipo_seguridad,
            nombre='Visor Industrial',
            marca='SafeOptic',
            precio=40000,
            stock=20,
            garantia_meses=12,
            publicado=True,
        )
        self.staff = User.objects.create_user(username='optico', password='Password123!', is_staff=True)
        for codename in ('manage_pedidoempresarial', 'manage_garantia'):
            self.staff.user_permissions.add(Permission.objects.get(codename=codename))

    def test_flujo_completo_empresa_receta_y_garantia(self):
        resp = self.client.post(
            reverse('crear_pedido_empresarial'),
            {
                'empresa_nombre': 'Minera Norte SpA',
                'empresa_rut': '76.123.456-0',
                'contacto_nombre': 'Carla Pérez',
                'contacto_correo': 'carla@minera.cl',
                'contacto_telefono': '+56911112222',
                'direccion_despacho': 'Av. Industrial 100',
                'notas': 'Entrega urgente',
                'trabajador_nombre': ['Juan Soto', 'Ana Díaz'],
                'trabajador_rut': ['16.482.915-4', '11.111.111-1'],
                'trabajador_correo': ['juan@minera.cl', 'ana@minera.cl'],
                'trabajador_telefono': ['', ''],
                'cargo_area': ['Terreno', 'Bodega'],
                'producto_id': [str(self.producto.id), str(self.producto.id)],
                'modo_receta': ['enlace_trabajador', 'sin_receta'],
                'indicaciones_opticas': ['Uso permanente', 'Neutro'],
            },
        )
        self.assertEqual(resp.status_code, 302)
        pedido = PedidoEmpresarial.objects.get(empresa_nombre='Minera Norte SpA')
        self.assertEqual(pedido.total_items, 2)
        self.assertEqual(pedido.estado, 'esperando_recetas')
        self.assertEqual(pedido.recetas_pendientes_count, 1)

        item_juan = DetallePedidoEmpresa.objects.get(pedido=pedido, trabajador_nombre='Juan Soto')
        archivo = SimpleUploadedFile('receta_juan.jpg', b'contenido-fake-imagen', content_type='image/jpeg')
        resp_rec = self.client.post(
            reverse('subir_receta_trabajador', args=[item_juan.token_receta]),
            {
                'receta': archivo,
                'indicaciones_opticas': 'Ojo izquierdo -1.5',
                'acepta_datos_trabajador': 'on',
            },
        )
        self.assertEqual(resp_rec.status_code, 302)
        item_juan.refresh_from_db()
        pedido.refresh_from_db()
        self.assertEqual(item_juan.estado_receta, 'recibida')
        self.assertEqual(pedido.recetas_pendientes_count, 0)
        self.assertEqual(pedido.estado, 'en_revision')

        self.client.force_login(self.staff)
        resp_ent = self.client.post(
            reverse('panel_empresa_detalle', args=[pedido.codigo]),
            {'accion': 'cambiar_estado', 'estado': 'entregado'},
        )
        self.assertEqual(resp_ent.status_code, 302)
        garantias = Garantia.objects.filter(detalle_empresa__pedido=pedido)
        self.assertEqual(garantias.count(), 2)

        gar_juan = garantias.get(titular_nombre='Juan Soto')
        self.client.logout()
        resp_busq = self.client.get(reverse('garantias_publico'), {'q': gar_juan.codigo})
        self.assertEqual(resp_busq.status_code, 200)
        self.assertContains(resp_busq, gar_juan.codigo)

        resp_reclamo = self.client.post(
            reverse('solicitar_reclamo_garantia', args=[gar_juan.codigo]),
            {
                'motivo': 'falla_marco',
                'descripcion': 'Se soltó la bisagra derecha al tercer día.',
                'correo_contacto': 'juan@minera.cl',
                'telefono_contacto': '+56988887777',
            },
        )
        self.assertEqual(resp_reclamo.status_code, 302)
        gar_juan.refresh_from_db()
        self.assertEqual(gar_juan.estado, 'en_reclamo')
        self.assertEqual(ReclamoGarantia.objects.filter(garantia=gar_juan).count(), 1)

    def test_opcion_empresa_en_solicitar_y_preseleccion_producto(self):
        resp_sol = self.client.get(reverse('solicitar_producto', args=[self.producto.id]))
        self.assertEqual(resp_sol.status_code, 200)
        self.assertContains(resp_sol, 'Empresa externa')
        self.assertContains(resp_sol, f'/empresas/nuevo/?producto={self.producto.id}')

        resp_emp = self.client.get(reverse('crear_pedido_empresarial') + f'?producto={self.producto.id}')
        self.assertEqual(resp_emp.status_code, 200)
        self.assertContains(resp_emp, f'value="{self.producto.id}" selected')
