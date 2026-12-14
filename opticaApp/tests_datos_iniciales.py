# Pruebas del comando cargar_datos_iniciales (base nueva sin datos).
from io import StringIO

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import TestCase

from opticaApp.models import Estado, TipoLente


def ejecutar():
    salida = StringIO()
    call_command('cargar_datos_iniciales', stdout=salida)
    return salida.getvalue()


class CargarDatosInicialesTests(TestCase):
    def test_crea_estados_tipos_y_roles_en_base_vacia(self):
        self.assertEqual(Estado.objects.count(), 0)
        ejecutar()
        self.assertEqual(
            list(Estado.objects.order_by('orden').values_list('orden', 'nombre')),
            [(1, 'Recibida'), (2, 'En revisión'), (3, 'En taller'),
             (4, 'Control de calidad'), (5, 'Lista para retiro'), (6, 'Entregada')])
        self.assertTrue(TipoLente.objects.filter(nombre='Lentes de seguridad').exists())
        self.assertEqual(TipoLente.objects.count(), 7)
        self.assertTrue(Group.objects.filter(name='Administradora').exists())
        self.assertTrue(Group.objects.filter(name='Asistente de ventas').exists())

    def test_se_puede_repetir_sin_duplicar(self):
        ejecutar()
        ejecutar()
        self.assertEqual(Estado.objects.count(), 6)
        self.assertEqual(TipoLente.objects.count(), 7)
        self.assertEqual(Group.objects.count(), 2)

    def test_respeta_cambios_hechos_desde_el_panel(self):
        ejecutar()
        Estado.objects.filter(orden=3).update(nombre='En laboratorio')
        TipoLente.objects.filter(nombre='Multifocales').update(activo=False)
        ejecutar()
        self.assertEqual(Estado.objects.get(orden=3).nombre, 'En laboratorio')
        self.assertEqual(Estado.objects.count(), 6)
        self.assertFalse(TipoLente.objects.get(nombre='Multifocales').activo)

    def test_no_crea_usuarios_ni_datos_bancarios(self):
        salida = ejecutar()
        self.assertEqual(User.objects.count(), 0)
        self.assertIn('datos bancarios', salida)

    def test_con_los_datos_cargados_ya_se_pueden_pedir_lentes(self):
        ejecutar()
        html = self.client.get('/solicitar/').content.decode()
        self.assertIn('Lentes de seguridad', html)
        self.assertNotIn('cargar_datos_iniciales', html)
