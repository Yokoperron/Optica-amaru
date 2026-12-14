# Pruebas del inicio de sesión del personal (pantalla propia de Óptica Amaru).
from django.contrib.auth.models import User
from django.test import TestCase


class LoginPersonalTests(TestCase):
    def setUp(self):
        self.personal = User.objects.create_user('ana', password='Clave-segura-123', is_staff=True)
        self.cliente = User.objects.create_user('cliente', password='Clave-segura-123', is_staff=False)

    def test_la_pantalla_es_de_optica_amaru_y_no_dice_django(self):
        html = self.client.get('/admin/login/').content.decode()
        self.assertIn('Acceso del personal', html)
        self.assertIn('logo.png', html)
        self.assertNotIn('Django', html)

    def test_entra_con_datos_correctos_y_va_al_panel(self):
        r = self.client.post('/admin/login/', {'username': 'ana', 'password': 'Clave-segura-123'})
        self.assertRedirects(r, '/panel/', fetch_redirect_response=False)

    def test_respeta_la_pagina_a_la_que_queria_ir(self):
        r = self.client.post('/admin/login/?next=/panel/calendario/',
                             {'username': 'ana', 'password': 'Clave-segura-123', 'next': '/panel/calendario/'})
        self.assertRedirects(r, '/panel/calendario/', fetch_redirect_response=False)

    def test_no_redirige_a_sitios_externos(self):
        r = self.client.post('/admin/login/',
                             {'username': 'ana', 'password': 'Clave-segura-123', 'next': 'https://malo.example.com/'})
        self.assertRedirects(r, '/panel/', fetch_redirect_response=False)

    def test_clave_incorrecta_muestra_mensaje_en_espanol(self):
        r = self.client.post('/admin/login/', {'username': 'ana', 'password': 'mala'})
        self.assertContains(r, 'Usuario o contraseña incorrectos')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_cuenta_sin_acceso_al_personal_no_entra(self):
        r = self.client.post('/admin/login/', {'username': 'cliente', 'password': 'Clave-segura-123'})
        self.assertContains(r, 'no tiene acceso al panel del personal')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_el_panel_sin_sesion_lleva_a_esta_pantalla(self):
        r = self.client.get('/panel/')
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r['Location'].startswith('/admin/login/'))

    def test_quien_ya_inicio_sesion_va_directo_al_panel(self):
        self.client.login(username='ana', password='Clave-segura-123')
        r = self.client.get('/admin/login/')
        self.assertRedirects(r, '/panel/', fetch_redirect_response=False)
