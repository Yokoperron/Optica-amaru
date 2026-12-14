from django.contrib.auth.models import User, Group, Permission
from django.test import TestCase
from django.urls import reverse

class MenuTests(TestCase):
    def setUp(self):
        self.g = User.objects.create_superuser('g', 'g@x.cl', 'Clave-Segura-123')
        self.a = User.objects.create_user('as', password='Clave-Segura-123', is_staff=True)
        gr = Group.objects.create(name='Asistente de ventas')
        gr.permissions.set(Permission.objects.filter(codename__in=[
            'view_solicitud','change_solicitud','view_productolente','view_convenio',
            'view_solicitudconvenio','deliver_solicitudconvenio']))
        self.a.groups.add(gr)

    def test_visitante_ve_personal_y_no_gestion(self):
        r = self.client.get(reverse('inicio'))
        self.assertContains(r, 'Personal')
        self.assertContains(r, 'Catálogo'); self.assertContains(r, 'Garantías')
        self.assertNotContains(r, 'dropdown-toggle')

    def test_gerente_ve_gestion_completa_sin_mezclar(self):
        self.client.login(username='g', password='Clave-Segura-123')
        r = self.client.get(reverse('lista_solicitudes'))
        for txt in ['Gestión','Panel de gestión','Calendario de citas','Horario de atención','Convenios',
                    'Retiros con QR','Pedidos de empresas','Garantías y reclamos','Portada del inicio','Usuarios y roles','Cerrar sesión']:
            self.assertContains(r, txt)
        self.assertNotContains(r, 'Empresas (Panel)'); self.assertNotContains(r, 'Garantías (Panel)')
        self.assertNotContains(r, 'Panel convenios')
        for txt in ['Catálogo','Empresas','Garantías']:
            self.assertContains(r, txt)

    def test_asistente_ve_menos(self):
        self.client.login(username='as', password='Clave-Segura-123')
        r = self.client.get(reverse('lista_solicitudes'))
        self.assertContains(r, 'Gestión'); self.assertContains(r, 'Panel de gestión'); self.assertContains(r, 'Retiros con QR')
        for txt in ['Usuarios y roles','Calendario de citas','Horario de atención','Pedidos de empresas','Garantías y reclamos','Portada del inicio']:
            self.assertNotContains(r, txt)

    def test_panel_orden_y_pluralizacion(self):
        self.client.login(username='g', password='Clave-Segura-123')
        h = self.client.get(reverse('lista_solicitudes')).content.decode()
        self.assertIn('accesos-rapidos', h)
        self.assertLess(h.index('id="solicitudes"'), h.index('id="comprobantes-pago"'))
        self.assertLess(h.index('id="comprobantes-pago"'), h.index('id="catalogo-lentes"'))
        self.assertLess(h.index('id="catalogo-lentes"'), h.index('id="reservas-horas"'))
        self.assertNotIn('Administración de la óptica', h)
        self.assertIn('0 productos', h)
