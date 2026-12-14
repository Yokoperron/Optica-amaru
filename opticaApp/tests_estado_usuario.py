from django.contrib.auth.models import User, Group
from django.test import TestCase
from django.urls import reverse

class EstadoUsuarioTests(TestCase):
    def setUp(self):
        self.gerente = User.objects.create_superuser('gerente', 'g@x.cl', 'Clave-Segura-123')
        self.otra_gerente = User.objects.create_superuser('gerente2', 'g2@x.cl', 'Clave-Segura-123')
        self.asist = User.objects.create_user('asist', password='Clave-Segura-123', is_staff=True)
        self.admin = User.objects.create_user('adm', password='Clave-Segura-123', is_staff=True)

    def url(self, u): return reverse('cambiar_estado_usuario', args=[u.pk])

    def test_desactiva_y_reactiva(self):
        self.client.login(username='gerente', password='Clave-Segura-123')
        self.client.post(self.url(self.asist)); self.asist.refresh_from_db()
        self.assertFalse(self.asist.is_active)
        self.client.post(self.url(self.asist)); self.asist.refresh_from_db()
        self.assertTrue(self.asist.is_active)

    def test_desactivado_no_puede_entrar(self):
        self.client.login(username='gerente', password='Clave-Segura-123')
        self.client.post(self.url(self.asist)); self.client.logout()
        self.assertFalse(self.client.login(username='asist', password='Clave-Segura-123'))

    def test_no_puede_desactivarse_a_si_misma_ni_a_otra_gerente(self):
        self.client.login(username='gerente', password='Clave-Segura-123')
        self.client.post(self.url(self.gerente)); self.gerente.refresh_from_db()
        self.assertTrue(self.gerente.is_active)
        self.client.post(self.url(self.otra_gerente)); self.otra_gerente.refresh_from_db()
        self.assertTrue(self.otra_gerente.is_active)

    def test_personal_no_gerente_recibe_403(self):
        self.client.login(username='adm', password='Clave-Segura-123')
        r = self.client.post(self.url(self.asist))
        self.assertEqual(r.status_code, 403)
        self.asist.refresh_from_db(); self.assertTrue(self.asist.is_active)

    def test_get_no_cambia_nada(self):
        self.client.login(username='gerente', password='Clave-Segura-123')
        r = self.client.get(self.url(self.asist))
        self.assertEqual(r.status_code, 405)
        self.asist.refresh_from_db(); self.assertTrue(self.asist.is_active)

    def test_lista_muestra_botones(self):
        self.client.login(username='gerente', password='Clave-Segura-123')
        r = self.client.get(reverse('gestion_usuarios'))
        self.assertContains(r, 'Desactivar')
        self.client.post(self.url(self.asist))
        r = self.client.get(reverse('gestion_usuarios'))
        self.assertContains(r, 'Reactivar')
