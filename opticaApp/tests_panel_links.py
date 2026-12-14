from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

class PanelLinksTests(TestCase):
    def test_panel_gerente_no_envia_al_admin_de_django(self):
        User.objects.create_superuser('g', 'g@x.cl', 'Clave-Segura-123')
        self.client.login(username='g', password='Clave-Segura-123')
        r = self.client.get(reverse('lista_solicitudes'))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertNotIn('/admin/opticaApp/', html)
        self.assertIn(reverse('calendario_admin'), html)
        self.assertIn(reverse('agregar_lente'), html)
        self.assertIn('id="catalogo-lentes"', html)
        self.assertIn('id="reservas-horas"', html)
