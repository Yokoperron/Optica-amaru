import tempfile
from django.core import mail
from django.test import TestCase, override_settings

from .models import PedidoEmpresarial, ProductoLente, TipoLente
from .tests_entrega_util import datos_entrega


def dv(n):
    s, m = 0, 2
    for ch in reversed(str(n)):
        s += int(ch) * m
        m = 2 if m == 7 else m + 1
    r = 11 - s % 11
    return 'K' if r == 10 else '0' if r == 11 else str(r)


def rut(n):
    return f'{n}-{dv(n)}'


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(), EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    EMAIL_HOST='localhost',
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class PedidoEmpresaFlujoTests(TestCase):
    def setUp(self):
        t = TipoLente.objects.create(nombre='Lentes de seguridad')
        self.seg = ProductoLente.objects.create(tipo_lente=t, nombre='Seguridad ANSI', marca='3M', precio=35000, stock=50, publicado=True)
        self.opt = ProductoLente.objects.create(tipo_lente=t, nombre='Marco', marca='M', precio=49990, stock=50, publicado=True)

    def datos(self, filas, **extra):
        d = {'empresa_nombre': 'Minera SpA', 'empresa_rut': rut(76123456), 'contacto_nombre': 'Ana',
             'contacto_correo': 'ana@minera.cl', 'contacto_telefono': '+56911112222', 'direccion_despacho': 'Faena', 'notas': ''}
        d['trabajador_nombre'] = [f[0] for f in filas]
        d['trabajador_rut'] = [f[1] for f in filas]
        d['producto_id'] = [str(f[2]) for f in filas]
        n = len(filas)
        d['trabajador_correo'] = [''] * n
        d['trabajador_telefono'] = [''] * n
        d['cargo_area'] = ['Operador'] * n
        d['modo_receta'] = ['sin_receta'] * n
        d['indicaciones_opticas'] = [''] * n
        d.update(extra)
        return d

    def test_error_en_una_fila_conserva_todas_las_demas(self):
        filas = [(f'Trabajador {i}', rut(12000000 + i), self.seg.pk) for i in range(8)]
        filas[3] = ('Trabajador 3', '11.111.111-9', self.seg.pk)
        r = self.client.post('/empresas/nuevo/', self.datos(filas))
        html = r.content.decode()
        self.assertEqual(html.count('name="trabajador_nombre"'), 8)
        self.assertIn('Trabajador 7', html)
        self.assertIn('Trabajador #4', html)
        self.assertEqual(PedidoEmpresarial.objects.count(), 0)

    def test_pedido_ok_envia_correo_con_codigo(self):
        filas = [('Juan', rut(12000001), self.seg.pk)]
        r = self.client.post('/empresas/nuevo/', self.datos(filas))
        self.assertEqual(r.status_code, 302)
        ped = PedidoEmpresarial.objects.get()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['ana@minera.cl'])
        self.assertIn(ped.codigo, mail.outbox[0].body)
        self.assertIn(str(ped.token_empresa), mail.outbox[0].body)

    def test_mismo_rut_y_mismo_lente_se_rechaza_pero_otro_lente_se_acepta(self):
        r = self.client.post('/empresas/nuevo/', self.datos([('Juan', rut(12000001), self.seg.pk), ('Juan', rut(12000001), self.seg.pk)]))
        self.assertEqual(PedidoEmpresarial.objects.count(), 0)
        self.assertIn('ya agregaste a este RUT', r.content.decode())
        self.client.post('/empresas/nuevo/', self.datos([('Juan', rut(12000001), self.seg.pk), ('Juan', rut(12000001), self.opt.pk)]))
        self.assertEqual(PedidoEmpresarial.objects.get().items.count(), 2)

    def test_precios_con_punto_de_miles(self):
        html = self.client.get('/empresas/nuevo/').content.decode()
        self.assertIn('$35.000', html)
        self.client.post('/empresas/nuevo/', self.datos([('Juan', rut(12000001), self.seg.pk)]))
        ped = PedidoEmpresarial.objects.get()
        self.assertIn('$35.000', self.client.get(f'/empresas/pedido/{ped.codigo}/').content.decode())

    def test_correo_al_cambiar_estado_y_al_entregar(self):
        from django.contrib.auth.models import User
        self.client.post('/empresas/nuevo/', self.datos([('Juan', rut(12000001), self.seg.pk)]))
        ped = PedidoEmpresarial.objects.get()
        ped.pagos.update(estado='Pago confirmado')   # el pago ya fue confirmado: recién ahí el pedido puede avanzar
        mail.outbox.clear()
        g = User.objects.create_superuser('g', 'g@x.cl', 'x')
        self.client.force_login(g)
        self.client.post(f'/panel/empresas/{ped.codigo}/', {'accion': 'cambiar_estado', 'estado': 'aprobado'})
        self.client.post(f'/panel/empresas/{ped.codigo}/', {'accion': 'cambiar_estado', 'estado': 'aprobado'})  # sin cambio: no repite
        self.assertEqual(len(mail.outbox), 1)
        self.client.post(f'/panel/empresas/{ped.codigo}/', {'accion': 'cambiar_estado', 'estado': 'listo_despacho'})
        self.assertEqual(len(mail.outbox), 2)
        self.client.post(f'/panel/empresas/{ped.codigo}/entrega/', datos_entrega('Ana', rut(12000001)))
        self.assertEqual(len(mail.outbox), 3)
        self.assertIn('garantías', mail.outbox[2].body)
