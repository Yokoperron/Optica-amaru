# Comando de Django que crea una persona del personal y le asigna un rol.
#
# Uso:  python manage.py crear_personal nombre_de_usuario "Asistente de ventas"
# La contraseña se pide por pantalla (no se escribe en el comando, así no queda
# guardada en el historial de la terminal).
#
# Hace lo mismo que la pantalla "Usuarios y roles", pero desde la terminal.
# Sirve para crear usuarios en cualquier base (local o Aiven) sin abrir el admin.

from getpass import getpass  # pide la contraseña sin mostrarla en pantalla

from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Crea un usuario del personal y le asigna un rol (grupo)'

    def add_arguments(self, parser):
        # Los dos datos que se escriben después del nombre del comando
        parser.add_argument('username', help='Nombre de usuario para iniciar sesión')
        parser.add_argument('rol', help='Nombre exacto del rol, ej: "Asistente de ventas"')

    def handle(self, *args, **options):
        username = options['username']

        # 1) El rol debe existir (se crea con: python manage.py crear_roles)
        try:
            grupo = Group.objects.get(name=options['rol'])
        except Group.DoesNotExist:
            raise CommandError(f'No existe el rol "{options["rol"]}". Corre primero: python manage.py crear_roles')

        # 2) El usuario no debe existir
        if User.objects.filter(username=username).exists():
            raise CommandError(f'Ya existe un usuario llamado "{username}".')

        # 3) La contraseña se pide dos veces y se revisa con las reglas de Django
        clave = getpass('Contraseña: ')
        if clave != getpass('Repite la contraseña: '):
            raise CommandError('Las contraseñas no coinciden.')
        try:
            validate_password(clave)
        except ValidationError as error:
            raise CommandError(' '.join(error.messages))

        # 4) create_user guarda la contraseña cifrada (nunca en texto)
        #    is_staff=True es necesario para poder iniciar sesión por /admin/login/
        #    No se da is_superuser: ese poder es solo de la gerente
        usuario = User.objects.create_user(username=username, password=clave, is_staff=True)
        usuario.groups.set([grupo])

        self.stdout.write(self.style.SUCCESS(f'Usuario "{username}" creado con el rol "{grupo.name}".'))
