# Comando de Django que carga los datos mínimos para que el sistema funcione en una base nueva.
#
# Una base recién migrada tiene las tablas pero están vacías. Sin estos datos, por ejemplo,
# nadie puede pedir lentes (no hay estados ni tipos de lente) ni crear personal (no hay roles).
#
# Uso:  python manage.py cargar_datos_iniciales
#
# Se puede ejecutar varias veces sin problema: crea solo lo que falta, no duplica
# ni pisa lo que ya se haya cambiado desde el panel.
#
# Lo que NO hace (a propósito): crear usuarios con contraseña, ni cargar datos bancarios
# reales, ni productos. Eso se hace aparte (ver el mensaje final del comando).

from django.core.management import call_command
from django.core.management.base import BaseCommand

from opticaApp.models import DatosBancarios, Estado, TipoLente

# Los 6 pasos de la línea de tiempo de una solicitud. El número de "orden" es importante:
# el sistema se apoya en él (5 = Lista para retiro, 6 = Entregada).
ESTADOS = [
    (1, 'Recibida'),
    (2, 'En revisión'),
    (3, 'En taller'),
    (4, 'Control de calidad'),
    (5, 'Lista para retiro'),
    (6, 'Entregada'),
]

# Tipos de lente con los que parte el catálogo (los mismos de base.sql).
TIPOS_LENTE = [
    'Lentes de lectura',
    'Lentes para ver de lejos',
    'Multifocales',
    'Renovación con receta',
    'Solo cambio de cristales',
    'Lentes de seguridad',
    'Otros',
]


class Command(BaseCommand):
    help = 'Carga estados, tipos de lente y roles en una base nueva (se puede repetir sin duplicar)'

    def handle(self, *args, **options):
        # 1) Estados: se busca por "orden"; si ya existe uno con ese número no se toca
        #    (así, si la óptica le cambió el nombre desde el panel, se respeta).
        nuevos = 0
        for orden, nombre in ESTADOS:
            _, creado = Estado.objects.get_or_create(orden=orden, defaults={'nombre': nombre})
            nuevos += creado
        self.stdout.write(f'Estados: {nuevos} creados, {len(ESTADOS) - nuevos} ya existían')

        # 2) Tipos de lente: se busca por nombre.
        nuevos = 0
        for posicion, nombre in enumerate(TIPOS_LENTE, start=1):
            _, creado = TipoLente.objects.get_or_create(nombre=nombre, defaults={'orden': posicion})
            nuevos += creado
        self.stdout.write(f'Tipos de lente: {nuevos} creados, {len(TIPOS_LENTE) - nuevos} ya existían')

        # 3) Roles del personal (usa el comando que ya existe).
        call_command('crear_roles', stdout=self.stdout)

        self.stdout.write(self.style.SUCCESS('Datos iniciales listos.'))

        # Recordatorio de lo que falta y no se puede cargar solo.
        self.stdout.write('')
        self.stdout.write('Falta hacer a mano:')
        self.stdout.write('  - Crear al administrador:  python manage.py createsuperuser')
        self.stdout.write('  - Crear al personal:       python manage.py crear_personal usuario "Asistente de ventas"')
        if not DatosBancarios.objects.filter(activo=True).exists():
            self.stdout.write(self.style.WARNING(
                '  - Cargar los datos bancarios (si no, la pantalla de pago no muestra a dónde transferir)'))
        self.stdout.write('  - Cargar los productos del catálogo y el horario de atención desde el panel')
