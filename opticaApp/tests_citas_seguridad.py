import datetime
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, Client
from django.utils import timezone

from .models import Cita, Cliente, HorarioAtencion


def proximo_lunes():
    d = timezone.localdate() + datetime.timedelta(days=1)
    while d.weekday() != 0:
        d += datetime.timedelta(days=1)
    return d


class CitasSeguridadTests(TestCase):
    def setUp(self):
        HorarioAtencion.objects.create(dia=0, hora_inicio=datetime.time(9), hora_fin=datetime.time(12), duracion_min=30)
        self.lunes = proximo_lunes()

    def datos(self, **extra):
        d = dict(rut='11.111.111-1', nombre='Pedro Soto', telefono='+56922223333', email='pedro@example.com',
                 contacto='WhatsApp', motivo='Examen', fecha=self.lunes.isoformat(), hora='09:00', acepta_datos='on')
        d.update(extra)
        return d

    def test_comprobante_se_abre_con_codigo_largo_y_no_con_numero(self):
        r = self.client.post('/pedir-hora/', self.datos())
        cita = Cita.objects.get()
        self.assertEqual(r.status_code, 302)
        self.assertIn(str(cita.token_cancelacion), r['Location'])
        self.assertEqual(self.client.get(r['Location']).status_code, 200)
        # adivinar el número correlativo ya no funciona
        self.assertEqual(Client().get(f'/pedir-hora/listo/{cita.pk}/').status_code, 404)

    def test_codigo_inexistente_da_404(self):
        self.assertEqual(Client().get('/pedir-hora/listo/00000000-0000-0000-0000-000000000000/').status_code, 404)

    def test_reservar_con_rut_ajeno_no_cambia_datos(self):
        self.client.post('/pedir-hora/', self.datos())
        self.client.post('/pedir-hora/', self.datos(nombre='Otro', email='otro@x.cl', telefono='+56900000000', hora='09:30'))
        c = Cliente.objects.get(rut='11111111-1')
        self.assertEqual((c.nombre, c.email, c.telefono), ('Pedro Soto', 'pedro@example.com', '+56922223333'))
        self.assertEqual(Cita.objects.count(), 2)


class PanelConveniosPermisosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('crear_roles', verbosity=0)

    def test_staff_sin_permisos_no_entra(self):
        u = User.objects.create_user('s', password='x', is_staff=True)
        self.client.force_login(u)
        self.assertIn(self.client.get('/panel/convenios/').status_code, (302, 403))

    def test_asistente_y_gerente_si_entran(self):
        from django.contrib.auth.models import Group
        a = User.objects.create_user('a', password='x', is_staff=True)
        a.groups.add(Group.objects.get(name='Asistente de ventas'))
        g = User.objects.create_superuser('g', 'g@x.cl', 'x')
        for u in (a, g):
            c = Client(); c.force_login(u)
            self.assertEqual(c.get('/panel/convenios/').status_code, 200)
