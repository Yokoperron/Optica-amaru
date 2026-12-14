from django.contrib.auth.models import User, Group, Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
import tempfile, shutil
from opticaApp.models import ProductoLente, TipoLente, Estado, Cliente, Solicitud

PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
       b'\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x9a\xa0\xa0\x00\x00\x00\x00IEND\xaeB`\x82')
TMP = tempfile.mkdtemp()

@override_settings(MEDIA_ROOT=TMP, STORAGES={'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'}, 'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class LentesTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass(); shutil.rmtree(TMP, ignore_errors=True)

    def setUp(self):
        self.g = User.objects.create_superuser('g', 'g@x.cl', 'Clave-Segura-123')
        self.asist = User.objects.create_user('as', password='Clave-Segura-123', is_staff=True)
        gr = Group.objects.create(name='Asistente de ventas')
        gr.permissions.set(Permission.objects.filter(codename__in=['view_solicitud','view_productolente']))
        self.asist.groups.add(gr)
        self.lente = ProductoLente.objects.create(nombre='Aro A', marca='M1', precio=1000, stock=3,
                                                  imagen=SimpleUploadedFile('a.png', PNG, 'image/png'))

    def datos(self, **kw):
        d = dict(nombre='Aro A', marca='M1', descripcion='', precio=1000, stock=3,
                 garantia_meses=6, cobertura_garantia='x', publicado='on')
        d.update(kw); return d

    def test_editar_cambia_precio_y_conserva_foto(self):
        self.client.login(username='g', password='Clave-Segura-123')
        foto = self.lente.imagen.name
        r = self.client.post(reverse('editar_lente', args=[self.lente.pk]), self.datos(precio=2500, stock=9))
        self.assertRedirects(r, reverse('lista_solicitudes'))
        self.lente.refresh_from_db()
        self.assertEqual((self.lente.precio, self.lente.stock), (2500, 9))
        self.assertEqual(self.lente.imagen.name, foto)
        self.assertEqual(ProductoLente.objects.count(), 1)   # no creo uno nuevo

    def test_pantalla_editar_se_ve_como_edicion(self):
        self.client.login(username='g', password='Clave-Segura-123')
        r = self.client.get(reverse('editar_lente', args=[self.lente.pk]))
        self.assertContains(r, 'Editar lente'); self.assertContains(r, 'Guardar cambios')
        self.assertNotContains(r, '```')

    def test_eliminar_lente_sin_uso(self):
        self.client.login(username='g', password='Clave-Segura-123')
        self.client.post(reverse('eliminar_lente', args=[self.lente.pk]))
        self.assertEqual(ProductoLente.objects.count(), 0)

    def test_no_elimina_lente_con_solicitudes(self):
        self.client.login(username='g', password='Clave-Segura-123')
        tipo = TipoLente.objects.create(nombre='T', slug='t') if 'slug' in [f.name for f in TipoLente._meta.fields] else TipoLente.objects.create(nombre='T')
        est = Estado.objects.create(nombre='Recibida') if 'orden' not in [f.name for f in Estado._meta.fields] else Estado.objects.create(nombre='Recibida', orden=1)
        cli = Cliente.objects.create(nombre='C', rut='1-9', telefono='1', email='c@x.cl')
        Solicitud.objects.create(folio='AMR-TEST01', cliente=cli, tipo=tipo, estado=est, producto=self.lente)
        r = self.client.post(reverse('eliminar_lente', args=[self.lente.pk]), follow=True)
        self.assertEqual(ProductoLente.objects.count(), 1)
        self.assertContains(r, 'No se puede eliminar')

    def test_eliminar_con_get_no_hace_nada(self):
        self.client.login(username='g', password='Clave-Segura-123')
        r = self.client.get(reverse('eliminar_lente', args=[self.lente.pk]))
        self.assertEqual(r.status_code, 405); self.assertEqual(ProductoLente.objects.count(), 1)

    def test_asistente_no_puede_editar_ni_eliminar(self):
        self.client.login(username='as', password='Clave-Segura-123')
        self.assertEqual(self.client.get(reverse('editar_lente', args=[self.lente.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('eliminar_lente', args=[self.lente.pk])).status_code, 403)
        self.assertEqual(ProductoLente.objects.count(), 1)
        r = self.client.get(reverse('lista_solicitudes'))
        self.assertNotContains(r, '/panel/lente/')

    def test_gerente_ve_botones_en_tabla(self):
        self.client.login(username='g', password='Clave-Segura-123')
        r = self.client.get(reverse('lista_solicitudes'))
        self.assertContains(r, reverse('editar_lente', args=[self.lente.pk]))
        self.assertContains(r, reverse('eliminar_lente', args=[self.lente.pk]))
