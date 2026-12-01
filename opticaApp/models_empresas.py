import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


def generar_codigo_pedido_empresa():
    alfabeto = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    return 'EMP-' + ''.join(secrets.choice(alfabeto) for _ in range(6))


def generar_codigo_garantia():
    alfabeto = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    return 'GAR-' + ''.join(secrets.choice(alfabeto) for _ in range(6))


def generar_codigo_reclamo():
    alfabeto = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    return 'REC-' + ''.join(secrets.choice(alfabeto) for _ in range(6))


def sumar_meses(fecha_base, meses):
    """Suma meses aproximando a 30 días por mes."""
    return fecha_base + timedelta(days=30 * max(int(meses or 0), 0))


class PedidoEmpresarial(models.Model):
    ESTADOS = [
        ('recibido', 'Pedido recibido'),
        ('esperando_recetas', 'Esperando recetas de trabajadores'),
        ('en_revision', 'En revisión técnica'),
        ('aprobado', 'Aprobado / En producción'),
        ('en_preparacion', 'En preparación'),
        ('listo_despacho', 'Listo para despacho o retiro'),
        ('entregado', 'Entregado'),
        ('cancelado', 'Cancelado'),
    ]

    idPedidoEmpresa = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=16, unique=True, default=generar_codigo_pedido_empresa)
    token_empresa = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    empresa_nombre = models.CharField(max_length=160)
    empresa_rut = models.CharField(max_length=15)
    contacto_nombre = models.CharField(max_length=150)
    contacto_correo = models.EmailField()
    contacto_telefono = models.CharField(max_length=30)
    direccion_despacho = models.CharField(max_length=250)
    notas = models.TextField(blank=True)

    estado = models.CharField(max_length=30, choices=ESTADOS, default='recibido')
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-fecha_creacion']
        permissions = [
            ('manage_pedidoempresarial', 'Puede gestionar pedidos empresariales'),
        ]

    @property
    def total_items(self):
        return self.items.count()

    @property
    def total_monto(self):
        return sum(item.precio_unitario for item in self.items.all())

    @property
    def recetas_pendientes_count(self):
        return self.items.filter(estado_receta='pendiente').count()

    @property
    def recetas_completadas_count(self):
        return self.items.filter(estado_receta__in=['recibida', 'validada', 'no_requiere']).count()

    def actualizar_estado_recetas(self):
        """Sincroniza el estado inicial del pedido según si faltan recetas."""
        if self.estado in ('recibido', 'esperando_recetas'):
            if self.recetas_pendientes_count > 0:
                self.estado = 'esperando_recetas'
            else:
                self.estado = 'en_revision'
            self.save(update_fields=['estado', 'fecha_actualizacion'])

    def __str__(self):
        return f'{self.codigo} · {self.empresa_nombre}'


class DetallePedidoEmpresa(models.Model):
    MODOS_RECETA = [
        ('enlace_trabajador', 'El trabajador sube su receta mediante enlace privado'),
        ('adjunta_empresa', 'La empresa adjunta la receta ahora'),
        ('evaluacion_optica', 'El trabajador agendará evaluación en Óptica Amaru'),
        ('sin_receta', 'Sin receta (lente neutro / seguridad estándar)'),
    ]

    ESTADOS_RECETA = [
        ('pendiente', 'Pendiente de receta'),
        ('recibida', 'Receta recibida'),
        ('no_requiere', 'No requiere receta'),
        ('validada', 'Receta validada'),
        ('observada', 'Receta con observaciones'),
    ]

    idDetalle = models.AutoField(primary_key=True)
    pedido = models.ForeignKey(
        PedidoEmpresarial,
        on_delete=models.CASCADE,
        related_name='items',
    )
    trabajador_nombre = models.CharField(max_length=150)
    trabajador_rut = models.CharField(max_length=15)
    trabajador_correo = models.EmailField(blank=True)
    trabajador_telefono = models.CharField(max_length=30, blank=True)
    cargo_area = models.CharField(max_length=120, blank=True)

    producto = models.ForeignKey(
        'opticaApp.ProductoLente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='items_empresa',
    )
    tipo_lente = models.ForeignKey(
        'opticaApp.TipoLente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='items_empresa',
    )
    filtro_azul = models.BooleanField(default=False)
    precio_unitario = models.PositiveIntegerField(default=0)

    modo_receta = models.CharField(
        max_length=30,
        choices=MODOS_RECETA,
        default='enlace_trabajador',
    )
    estado_receta = models.CharField(
        max_length=20,
        choices=ESTADOS_RECETA,
        default='pendiente',
    )
    receta = models.FileField(upload_to='empresas/recetas/', blank=True)
    indicaciones_opticas = models.TextField(blank=True)
    acepta_datos_trabajador = models.BooleanField(default=False)
    observacion_receta = models.TextField(blank=True)

    token_receta = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    fecha_receta_subida = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['idDetalle']

    def save(self, *args, **kwargs):
        if self.producto and not self.precio_unitario:
            self.precio_unitario = self.producto.precio
        if self.producto and not self.tipo_lente_id and self.producto.tipo_lente_id:
            self.tipo_lente_id = self.producto.tipo_lente_id
        super().save(*args, **kwargs)

    def __str__(self):
        prod = self.producto.nombre if self.producto else 'Producto por definir'
        return f'{self.trabajador_nombre} - {prod}'


class Garantia(models.Model):
    ESTADOS = [
        ('vigente', 'Vigente'),
        ('en_reclamo', 'Con reclamo en evaluación'),
        ('reemplazada', 'Reemplazo / Reparación aplicada'),
        ('vencida', 'Vencida'),
        ('anulada', 'Anulada'),
    ]

    idGarantia = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=16, unique=True, default=generar_codigo_garantia)

    solicitud = models.ForeignKey(
        'opticaApp.Solicitud',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='garantias',
    )
    solicitud_convenio = models.ForeignKey(
        'opticaApp.SolicitudConvenio',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='garantias',
    )
    detalle_empresa = models.ForeignKey(
        DetallePedidoEmpresa,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='garantias',
    )
    producto = models.ForeignKey(
        'opticaApp.ProductoLente',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='garantias',
    )

    titular_nombre = models.CharField(max_length=150)
    titular_rut = models.CharField(max_length=15)
    empresa_nombre = models.CharField(max_length=160, blank=True)
    meses_vigencia = models.PositiveIntegerField(default=6)
    cobertura = models.TextField(
        default='Cubre defectos de fabricación en marco y cristales bajo uso normal.',
    )

    fecha_inicio = models.DateField(default=timezone.localdate)
    fecha_vencimiento = models.DateField()
    estado = models.CharField(max_length=20, choices=ESTADOS, default='vigente')
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha_creacion']
        permissions = [
            ('manage_garantia', 'Puede gestionar garantías y reclamos'),
        ]

    def save(self, *args, **kwargs):
        if not self.fecha_vencimiento:
            inicio = self.fecha_inicio or timezone.localdate()
            self.fecha_vencimiento = sumar_meses(inicio, self.meses_vigencia)
        super().save(*args, **kwargs)

    @property
    def esta_vigente(self):
        if self.estado in ('vencida', 'anulada'):
            return False
        return timezone.localdate() <= self.fecha_vencimiento

    @property
    def origen_referencia(self):
        if self.solicitud:
            return f'Solicitud {self.solicitud.folio}'
        if self.solicitud_convenio:
            return f'Convenio {self.solicitud_convenio.codigo}'
        if self.detalle_empresa:
            return f'Empresa {self.detalle_empresa.pedido.codigo}'
        return 'Registro directo'

    @classmethod
    def crear_para_detalle_empresa(cls, detalle):
        if detalle.garantias.exists():
            return detalle.garantias.first()
        meses = detalle.producto.garantia_meses if detalle.producto else 6
        if meses == 0:
            return None
        cobertura = (
            detalle.producto.cobertura_garantia
            if detalle.producto and detalle.producto.cobertura_garantia
            else 'Cubre defectos de fabricación en marco y cristales bajo uso normal.'
        )
        hoy = timezone.localdate()
        return cls.objects.create(
            detalle_empresa=detalle,
            producto=detalle.producto,
            titular_nombre=detalle.trabajador_nombre,
            titular_rut=detalle.trabajador_rut,
            empresa_nombre=detalle.pedido.empresa_nombre,
            meses_vigencia=meses,
            cobertura=cobertura,
            fecha_inicio=hoy,
            fecha_vencimiento=sumar_meses(hoy, meses),
        )

    def __str__(self):
        return f'{self.codigo} · {self.titular_nombre}'


class ReclamoGarantia(models.Model):
    MOTIVOS = [
        ('defecto_fabricacion', 'Defecto de fabricación'),
        ('falla_marco', 'Falla en el marco o bisagras'),
        ('falla_cristal', 'Falla o desprendimiento en cristal / filtro'),
        ('adaptacion_receta', 'Problema de adaptación con la receta'),
        ('otro', 'Otro motivo'),
    ]

    ESTADOS = [
        ('recibido', 'Reclamo recibido'),
        ('en_evaluacion', 'En evaluación técnica'),
        ('aprobado', 'Garantía aprobada'),
        ('rechazado', 'No cubierto por garantía'),
        ('resuelto', 'Resuelto / Entregado'),
    ]

    idReclamo = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=16, unique=True, default=generar_codigo_reclamo)
    garantia = models.ForeignKey(
        Garantia,
        on_delete=models.CASCADE,
        related_name='reclamos',
    )
    motivo = models.CharField(max_length=30, choices=MOTIVOS)
    descripcion = models.TextField()
    evidencia = models.FileField(upload_to='garantias/evidencias/', blank=True)
    correo_contacto = models.EmailField()
    telefono_contacto = models.CharField(max_length=30, blank=True)

    estado = models.CharField(max_length=20, choices=ESTADOS, default='recibido')
    respuesta_optica = models.TextField(blank=True)
    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reclamos_garantia_revisados',
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_resolucion = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-fecha_creacion']

    def __str__(self):
        return f'{self.codigo} ({self.garantia.codigo})'
