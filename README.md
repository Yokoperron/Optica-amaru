<p align="center">
  <img src="static/img/logo.png" alt="Óptica Amaru" width="180">
</p>

<h1 align="center">Óptica Amaru</h1>

<p align="center">
  <strong>Plataforma web integral de gestión óptica, convenios digitales, pedidos empresariales B2B, agenda de citas y garantías.</strong>
</p>

<p align="center">
  <a href="https://optica-amaru.onrender.com/">🌐 Ver aplicación en producción</a>
  &nbsp;·&nbsp;
  <a href="#funcionalidades-principales">✨ Funcionalidades</a>
  &nbsp;·&nbsp;
  <a href="#instalación-y-puesta-en-marcha">🚀 Instalación</a>
  &nbsp;·&nbsp;
  <a href="#pruebas-automatizadas">🧪 Pruebas</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Django-4.2.30-092E20?style=flat-square&logo=django&logoColor=white" alt="Django 4.2.30">
  <img src="https://img.shields.io/badge/MySQL-XAMPP%20%2F%20Aiven-4479A1?style=flat-square&logo=mysql&logoColor=white" alt="MySQL">
  <img src="https://img.shields.io/badge/Bootstrap-5.3-7952B3?style=flat-square&logo=bootstrap&logoColor=white" alt="Bootstrap 5.3">
  <img src="https://img.shields.io/badge/Deploy-Render-46E3B7?style=flat-square&logo=render&logoColor=black" alt="Render">
</p>

---

## Acerca del proyecto

**Óptica Amaru** es una aplicación web desarrollada en **Django** para digitalizar la atención al cliente y la operación interna de la óptica (Calama, Chile). Permite a clientes particulares, beneficiarios de convenios y empresas gestionar solicitudes de lentes, recetas médicas, reservas de exámenes visuales, pagos, retiros con firma digital y garantías desde un solo lugar, sin papeleo ni filas.

> Proyecto desarrollado en el marco del **Proyecto Integrado INACAP — Sección D-FB50**.

---

## Funcionalidades principales

### 1. Portal de clientes particulares
- **Catálogo y portada dinámica**: Vitrina de lentes por categoría (`TipoLente`) con precios, stock, detalles de garantía y carrusel promocional administrable (`BannerInicio`).
- **Solicitud de lentes en línea (`/solicitar/`)**: Selección de modelo del catálogo o descripción de marco personalizado, carga de receta óptica, filtro de luz azul y tratamientos opcionales (*fotocromático, antirreflejo, polarizado y resistente a rayaduras*).
- **Pago por transferencia (`/pago/<folio>/`)**: Visualización de datos bancarios configurables, envío de comprobante y validación por parte del personal.
- **Agenda de exámenes visuales (`/pedir-hora/`)**: Consulta de horarios disponibles según la configuración semanal (`HorarioAtencion`) y cancelación segura mediante token (`/cancelar-hora`).
- **Seguimiento unificado (`/estado/`)**: Consulta por RUT y código para los tres flujos del sistema:
  - `AMR-XXXXXX` → Solicitud particular
  - `CNV-XXXXXX` → Solicitud de convenio
  - `EMP-XXXXXX` → Pedido empresarial

### 2. Convenios digitales (`/convenios/`)
- **Gestión de convenios institucionales**: Configuración de vigencia, beneficios, productos permitidos, requisitos y cuotas máximas para descuento por planilla.
- **Validación de pertenencia configurable**:
  - Verificación externa mediante enlace seguro enviado por correo al contacto de la institución (token con hash SHA-256 y expiración configurable).
  - Validación contra padrón interno de beneficiarios (`BeneficiarioPadronConvenio`).
  - Revisión administrativa interna.
- **Descuento por planilla y firma digital**: Declaración de autorización en cuotas firmada por el socio y portal de seguimiento (`/convenios/mis-solicitudes/`).
- **Retiro con código QR**: Emisión de autorización digital (`AUT-...`) con código QR en **SVG puro** (generado sin dependencias externas) verificable en tienda (`/panel/convenios/retiros/`).

### 3. Pedidos empresariales B2B (`/empresas/`)
- **Pedidos grupales (`/empresas/nuevo/`)**: Registro de múltiples trabajadores en una misma orden (`EMP-...`) con validación de pago por transferencia.
- **Gestión flexible de recetas por trabajador**:
  - Envío de enlace privado único (`/empresas/receta/<uuid>/`) para que cada trabajador suba su propia receta.
  - Receta adjunta directamente por la empresa.
  - Evaluación presencial en Óptica Amaru o lente neutro/seguridad sin receta.
- **Panel de seguimiento empresarial**: Control de recetas pendientes, estados técnicos y entrega del pedido.

### 4. Garantías y constancia de entrega (`/garantias/`)
- **Constancia de retiro con firma en pantalla**: Al entregar lentes (particulares, convenios o empresas) se registra receptor, RUT y firma manuscrita digital (`ConstanciaEntrega`).
- **Activación automática de garantías (`GAR-...`)**: Se genera automáticamente al registrar la entrega, calculando los meses de vigencia según el producto.
- **Portal de garantías y reclamos (`REC-...`)**: Consulta pública por código o RUT, ingreso de reclamos técnicos con evidencia y gestión de resoluciones en `/panel/garantias/`.

### 5. Panel administrativo, calendario y seguridad (`/panel/`)
- **Calendario administrativo con FullCalendar (`/panel/calendario/`)**:
  - Vistas mensual, semanal, diaria y de lista alimentadas desde `/panel/api/citas/`.
  - Creación de citas desde espacios libres, actualización de estado y reprogramación mediante *arrastrar y soltar* con validación de disponibilidad en servidor.
  - Contadores de citas (*pendientes, confirmadas, realizadas y canceladas*) y liberación automática del horario al cancelar.
- **Control de acceso por roles**: Permisos diferenciados para **Administradora**, **Asistente de ventas** y administración de usuarios/roles para superusuarios (`/panel/usuarios/`).
- **Privacidad y datos de salud**: Consentimiento explícito de uso de datos conforme a la **Ley N° 19.628** y enmascaramiento de RUT en las vistas del personal (`16.***.915-4`).

---

## Stack tecnológico

| Capa | Tecnologías |
| :--- | :--- |
| **Backend** | Python `3.12`, Django `4.2.30`, Gunicorn |
| **Base de datos** | MySQL (`mysqlclient`) — Local (XAMPP) y **Aiven Cloud MySQL** (SSL) |
| **Frontend** | Django Templates, Bootstrap `5.3.2`, CSS personalizado, JavaScript vanilla, FullCalendar (CDN) |
| **Archivos y media** | **Cloudinary** (`django-cloudinary-storage`, `Pillow`), **WhiteNoise** |
| **Correos transaccionales** | **Brevo API** (HTTPS) con respaldo SMTP / Consola |
| **Despliegue** | **Render** (`optica-amaru.onrender.com`) |

---

## Estructura del proyecto

```text
Optica-amaru-main/
├── OpticaAmaru/                 # Configuración principal de Django (settings, urls, wsgi, asgi)
├── opticaApp/                   # Aplicación principal
│   ├── models.py                # Modelos base (Cliente, Solicitud, Pago, Producto, Cita, Horario, Banner)
│   ├── models_convenios.py      # Convenios, padrón, verificaciones externas, autorizaciones QR e historial
│   ├── models_empresas.py       # Pedidos B2B, pagos empresa, constancias de entrega, garantías y reclamos
│   ├── views*.py                # Vistas públicas, panel de gestión, convenios, empresas y usuarios
│   ├── forms*.py                # Formularios y validaciones (RUT, recetas, firmas, pagos)
│   ├── services_*.py            # Lógica de negocio (correos Brevo, convenios, entregas, garantías, empresas)
│   ├── qr_utils.py              # Generador de códigos QR en SVG sin dependencias externas
│   ├── tratamientos.py          # Catálogo y mixin de tratamientos ópticos
│   ├── horarios.py              # Cálculo de bloques horarios y disponibilidad
│   ├── management/commands/     # Comandos CLI: cargar_datos_iniciales, crear_roles, crear_personal
│   ├── migrations/              # Migraciones de Django
│   └── tests*.py                # Suite de pruebas automatizadas (21 módulos)
├── templates/                   # Plantillas HTML (clientes, panel, convenios, empresas, garantías, emails)
├── static/                      # CSS (amaru.css), JS (RUT, firma, copiar código), imágenes y Ley 19.628
├── base.sql / baseAiven.sql     # Scripts SQL de apoyo con datos de ejemplo
├── requirements.txt             # Dependencias de Python
├── requirements.bat             # Instalador rápido de dependencias en Windows
└── manage.py
```

---

## Instalación y puesta en marcha

### Requisitos previos
- **Python 3.12** (ver [`.python-version`](.python-version))
- **MySQL 8 / MariaDB** (por ejemplo, XAMPP en entorno local)
- En Windows: herramientas de compilación C++ si `mysqlclient` requiere compilarse

### 1. Clonar el repositorio y crear entorno virtual

```bash
git clone <URL-DEL-REPOSITORIO>
cd Optica-amaru-main

python -m venv venv
# Windows (PowerShell)
.\venv\Scripts\Activate.ps1
# Linux / macOS
source venv/bin/activate
```

### 2. Instalar dependencias

```bash
pip install -r requirements.txt
```

> En Windows también puedes ejecutar `requirements.bat`.

### 3. Configurar variables de entorno

Crea un archivo `.env` en la raíz del proyecto (nunca lo subas al repositorio):

```env
SECRET_KEY=tu-clave-secreta-django

# Almacenamiento multimedia (Cloudinary)
CLOUDINARY_CLOUD_NAME=tu-cloud-name
CLOUDINARY_API_KEY=tu-api-key
CLOUDINARY_API_SECRET=tu-api-secret

# Correo transaccional (prioriza Brevo API por HTTPS)
BREVO_API_KEY=tu-api-key-de-brevo
DEFAULT_FROM_EMAIL=no-reply@opticaamaru.cl

# Opcional: respaldo SMTP (si no se usa Brevo ni consola)
EMAIL_HOST=
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=

# Solo para conexión a Aiven / despliegue en Render
# RENDER=1
# AIVEN_DB_PASSWORD=tu-password-aiven
```

<details>
<summary><strong>Referencia de variables de entorno</strong></summary>

| Variable | Obligatoria | Descripción |
| :--- | :---: | :--- |
| `SECRET_KEY` | Sí | Clave criptográfica de Django. |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | Sí* | Credenciales de Cloudinary para subir recetas, lentes, firmas y banners (`MediaCloudinaryStorage`). |
| `BREVO_API_KEY` | No | Clave API transaccional de Brevo (usada vía HTTPS, compatible con Render Free). |
| `DEFAULT_FROM_EMAIL` | No | Remitente por defecto (`no-reply@opticaamaru.cl`). |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | No | Respaldo SMTP; si no se definen, Django imprime los correos en consola. |
| `RENDER` | Solo prod | Cuando está definida, activa `DEBUG=False` y usa la base de datos `aiven`. |
| `AIVEN_DB_PASSWORD` | Solo prod | Contraseña de la base de datos MySQL en Aiven (requiere `ca.pem` en la raíz). |

</details>

### 4. Preparar la base de datos y cargar datos iniciales

1. Crea la base de datos local en MySQL/XAMPP con el nombre `optica_amaru_bd` (configurada en `OpticaAmaru/settings.py`).
2. Aplica las migraciones:
   ```bash
   python manage.py migrate
   ```
3. Carga los datos base indispensables (estados de solicitud, tipos de lente y roles del personal):
   ```bash
   python manage.py cargar_datos_iniciales
   ```
   *(Este comando es idempotente: puede ejecutarse varias veces sin duplicar registros.)*
4. Crea la cuenta de administración y cuentas del personal:
   ```bash
   python manage.py createsuperuser
   python manage.py crear_personal nombre_usuario "Asistente de ventas"
   ```
5. *(Opcional)* Si necesitas datos ficticios de demostración, revisa `base.sql`. Luego carga los datos bancarios, horarios de atención y productos del catálogo desde el panel o `/admin/`.

### 5. Ejecutar el servidor local

```bash
python manage.py runserver
```

Accede a `http://127.0.0.1:8000/` (portal público) y `http://127.0.0.1:8000/panel/` (gestión interna).

> **Nota:** FullCalendar y Bootstrap se cargan mediante CDN, por lo que se requiere conexión a Internet en el navegador para visualizar el calendario y los estilos.

---

## Comandos útiles de administración

| Comando | Descripción |
| :--- | :--- |
| `python manage.py cargar_datos_iniciales` | Crea los 6 estados de seguimiento, 7 tipos de lente y ejecuta `crear_roles`. |
| `python manage.py crear_roles` | Crea o actualiza los grupos `Administradora` y `Asistente de ventas` con sus permisos. |
| `python manage.py crear_personal <usuario> "<rol>"` | Crea un usuario `is_staff=True` solicitando contraseña de forma segura y le asigna su rol. |
| `python manage.py collectstatic` | Recopila archivos estáticos para despliegue con WhiteNoise. |

---

## Mapa de rutas principales

| Ruta | Acceso | Descripción |
| :--- | :---: | :--- |
| `/` | Público | Portada, marquesina, banners promocionales y lentes destacados |
| `/catalogo/` | Público | Catálogo completo y filtrado por tipo de lente |
| `/solicitar/` | Público | Formulario de solicitud de lentes con receta y tratamientos |
| `/pedir-hora/` · `/cancelar-hora` | Público | Reserva y cancelación de horas de atención |
| `/estado/` | Público | Consulta unificada de estado (`AMR`, `CNV`, `EMP`) |
| `/convenios/` | Público | Catálogo de convenios, solicitud y portal de beneficiario |
| `/empresas/` | Público | Pedidos grupales B2B, seguimiento y carga de receta por trabajador |
| `/garantias/` | Público | Consulta de garantías vigentes e ingreso de reclamos técnicos |
| `/panel/` | Personal | Panel principal de solicitudes y revisión de pagos |
| `/panel/calendario/` | Personal | Calendario interactivo de citas (FullCalendar) |
| `/panel/convenios/` | Personal | Dashboard de convenios, padrón, contactos verificadores y retiros QR |
| `/panel/empresas/` | Personal | Gestión de pedidos empresariales, pagos y entregas |
| `/panel/garantias/` | Personal | Evaluación y resolución de reclamos de garantía |
| `/panel/usuarios/` | Superusuario | Creación, asignación de roles y activación/desactivación de personal |

---

## Pruebas automatizadas

El proyecto incluye una suite de **21 módulos de pruebas** en `opticaApp/` que cubren solicitudes particulares, consulta unificada, citas y seguridad de horarios, convenios (catálogo, cuotas, verificación y QR), pedidos empresariales, pagos, garantías, firma de entrega, roles y menú.

Para ejecutar todas las pruebas:

```bash
python manage.py test opticaApp
```

---

## Despliegue en producción

La aplicación está configurada para desplegarse en **Render** conectada a **Aiven Cloud MySQL**:

- Al definir la variable `RENDER`, Django desactiva `DEBUG` y cambia automáticamente la base de datos principal a `aiven` (con certificado SSL `ca.pem`).
- Los archivos estáticos se sirven mediante **WhiteNoise** (`CompressedManifestStaticFilesStorage`).
- Los archivos multimedia se almacenan en **Cloudinary**.
- Los correos transaccionales utilizan **Brevo API** sobre HTTPS (puerto `443`), evitando bloqueos de puertos SMTP.
- Servidor WSGI recomendado:
  ```bash
  gunicorn OpticaAmaru.wsgi:application
  ```

---

## Guía rápida de Git para el equipo

<details>
<summary><strong>Ver flujo de trabajo con ramas, commits y reglas del equipo</strong></summary>

### Conceptos clave
| Término | Significado |
| :--- | :--- |
| **Clone** | Descargar el repositorio la primera vez con Git (evitar descarga como ZIP). |
| **Rama (`branch`)** | Copia paralela para trabajar una funcionalidad sin afectar a `main`. |
| **`main`** | Rama oficial estable; nunca se trabaja directamente sobre ella. |
| **Pull Request (PR)** | Solicitud en GitHub para revisar e integrar tu rama en `main`. |

### Flujo de trabajo diario

1. **Actualizar tu copia antes de empezar:**
   ```bash
   git status
   git pull
   ```
2. **Crear tu rama (solo la primera vez):**
   ```bash
   git checkout -b mi-rama-trabajo
   ```
3. **Guardar cambios seleccionando archivos explícitamente** *(evitar `git add .` para no subir archivos temporales o secretos)*:
   ```bash
   git status
   git add ruta/archivo1.py ruta/archivo2.html
   git commit -m "Descripción clara y breve del cambio"
   ```
   > **Seguridad:** Verifica que nunca se incluyan `.env`, contraseñas ni credenciales privadas en un commit.
4. **Traer cambios recientes de `main` y probar localmente:**
   ```bash
   git pull origin main
   python manage.py migrate
   python manage.py runserver
   ```
5. **Subir tu rama y abrir Pull Request en GitHub:**
   ```bash
   git push -u origin mi-rama-trabajo
   ```
   Luego presiona **Compare & pull request** en GitHub y avisa al equipo para revisión.

### Reglas del equipo para evitar conflictos
- Hacer `git pull` al comenzar y antes de subir cambios.
- Coordinar con el equipo antes de editar archivos compartidos críticos: `models.py`, `urls.py`, `settings.py` y `templates/base.html`.
- Crear migraciones de forma coordinada (una sola persona a la vez).
- Si necesitas deshacer el último commit local sin perder tus cambios: `git reset --soft HEAD~1`.

</details>
