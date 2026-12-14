import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from opticaApp.forms import rut_valido
from opticaApp.forms_entrega import ConstanciaEntregaForm
from opticaApp.services_entrega import guardar_constancia
from opticaApp.forms_empresas import (
    ComprobantePagoEmpresaForm,
    validar_archivo,
    GarantiaManualForm,
    PedidoEmpresarialForm,
    ReclamoGarantiaForm,
    ResolverReclamoGarantiaForm,
    SubirRecetaTrabajadorForm,
)
from opticaApp.services_empresas import notificar_pedido_empresa
from opticaApp.tratamientos import TRATAMIENTOS, codigos_a_texto, texto_a_codigos
from opticaApp.models import (
    DatosBancarios,
    DetallePedidoEmpresa,
    Garantia,
    PagoPedidoEmpresa,
    PedidoEmpresarial,
    ProductoLente,
    ReclamoGarantia,
    Solicitud,
    SolicitudConvenio,
    TipoLente,
)


def _puede_ver_pedido_empresa(request, pedido):
    token_q = request.GET.get('token', '').strip()
    if token_q and token_q == str(pedido.token_empresa):
        request.session[f'empresa_autorizada_{pedido.codigo}'] = True
        return True
    if request.session.get(f'empresa_autorizada_{pedido.codigo}'):
        return True
    if request.user.is_authenticated and request.user.is_staff:
        return True
    return False


# ==========================================
# PORTAL PÚBLICO / EMPRESAS EXTERNAS
# ==========================================

def empresas_inicio(request):
    tipos_lente = TipoLente.objects.filter(activo=True).order_by('orden', 'nombre')
    return render(request, 'empresas/inicio.html', {
        'tipos_lente': tipos_lente,
    })


def seguimiento_pedido_empresa(request):
    codigo = (request.GET.get('codigo') or request.POST.get('codigo') or '').strip().upper()
    rut_raw = (request.GET.get('rut') or request.POST.get('rut') or '').strip()
    if not codigo or not rut_raw:
        messages.error(request, 'Ingresa el código del pedido empresarial y el RUT de la empresa.')
        return redirect('empresas_inicio')

    rut_limpio = rut_valido(rut_raw)
    if not rut_limpio:
        messages.error(request, 'El RUT de la empresa no es válido.')
        return redirect('empresas_inicio')

    pedido = PedidoEmpresarial.objects.filter(codigo=codigo, empresa_rut=rut_limpio).first()
    if not pedido:
        messages.error(request, 'No encontramos un pedido empresarial con ese código y RUT.')
        return redirect('empresas_inicio')

    request.session[f'empresa_autorizada_{pedido.codigo}'] = True
    return redirect('detalle_pedido_empresa', codigo=pedido.codigo)


def crear_pedido_empresarial(request):
    productos = ProductoLente.objects.filter(publicado=True).select_related('tipo_lente').order_by('tipo_lente__orden', 'nombre')
    producto_preseleccionado_id = request.GET.get('producto', '').strip()
    filas_conservadas = [{'producto_id': producto_preseleccionado_id, 'modo': 'enlace_trabajador'}]

    if request.method == 'POST':
        form = PedidoEmpresarialForm(request.POST)
        nombres = request.POST.getlist('trabajador_nombre')
        ruts = request.POST.getlist('trabajador_rut')
        correos = request.POST.getlist('trabajador_correo')
        telefonos = request.POST.getlist('trabajador_telefono')
        cargos = request.POST.getlist('cargo_area')
        productos_ids = request.POST.getlist('producto_id')
        modos_receta = request.POST.getlist('modo_receta')
        indicaciones_list = request.POST.getlist('indicaciones_opticas')

        filas_validas = []
        errores_filas = []
        filas_ctx = []        # lo que la empresa escribió, para devolverlo si hay un error
        vistos = set()

        total_filas = len(nombres)
        if total_filas == 0:
            errores_filas.append('Debes agregar al menos un trabajador al pedido.')

        productos_map = {str(p.id): p for p in productos}

        for idx in range(total_filas):
            nombre_t = (nombres[idx] if idx < len(nombres) else '').strip()
            rut_t_raw = (ruts[idx] if idx < len(ruts) else '').strip()
            correo_t = (correos[idx] if idx < len(correos) else '').strip()
            tel_t = (telefonos[idx] if idx < len(telefonos) else '').strip()
            cargo_t = (cargos[idx] if idx < len(cargos) else '').strip()
            prod_id = (productos_ids[idx] if idx < len(productos_ids) else '').strip()
            modo = (modos_receta[idx] if idx < len(modos_receta) else 'enlace_trabajador').strip()
            indic = (indicaciones_list[idx] if idx < len(indicaciones_list) else '').strip()
            filtro_azul = request.POST.get(f'filtro_azul_{idx}') == 'on'
            tratamientos = codigos_a_texto(request.POST.getlist(f'tratamientos_{idx}'))
            archivo_receta = request.FILES.get(f'receta_{idx}')

            filas_ctx.append({
                'nombre': nombre_t, 'rut': rut_t_raw, 'correo': correo_t, 'cargo': cargo_t,
                'producto_id': prod_id, 'modo': modo, 'indicaciones': indic,
                'filtro_azul': filtro_azul, 'tratamientos': texto_a_codigos(tratamientos), 'error': '',
            })

            if not nombre_t:
                errores_filas.append(f'Trabajador #{idx + 1}: falta el nombre completo.')
                continue

            rut_t = rut_valido(rut_t_raw)
            if not rut_t:
                errores_filas.append(f'Trabajador #{idx + 1} ({nombre_t}): el RUT "{rut_t_raw}" no es válido.')
                continue

            producto_obj = productos_map.get(prod_id)
            if not producto_obj:
                errores_filas.append(f'Trabajador #{idx + 1} ({nombre_t}): debes seleccionar un producto del catálogo.')
                continue

            if (rut_t, prod_id) in vistos:
                errores_filas.append(
                    f'Trabajador #{idx + 1} ({nombre_t}): ya agregaste a este RUT con el mismo lente. '
                    'Si necesita otro par, elige un lente distinto; si no, quita la fila repetida.'
                )
                continue
            vistos.add((rut_t, prod_id))

            if modo == 'adjunta_empresa' and not archivo_receta:
                errores_filas.append(
                    f'Trabajador #{idx + 1} ({nombre_t}): elegiste adjuntar la receta ahora, pero no seleccionaste archivo.'
                )
                continue

            if archivo_receta:
                try:
                    validar_archivo(archivo_receta)
                except ValidationError as e:
                    errores_filas.append(f'Trabajador #{idx + 1} ({nombre_t}): {e.messages[0]}')
                    continue

            if modo == 'adjunta_empresa':
                estado_receta = 'recibida'
            elif modo == 'sin_receta':
                estado_receta = 'no_requiere'
            else:
                estado_receta = 'pendiente'

            filas_validas.append({
                'trabajador_nombre': nombre_t,
                'trabajador_rut': rut_t,
                'trabajador_correo': correo_t,
                'trabajador_telefono': tel_t,
                'cargo_area': cargo_t,
                'producto': producto_obj,
                'tipo_lente': producto_obj.tipo_lente,
                'filtro_azul': filtro_azul,
                'tratamientos': tratamientos,
                'precio_unitario': producto_obj.precio,
                'modo_receta': modo,
                'estado_receta': estado_receta,
                'receta': archivo_receta,
                'indicaciones_opticas': indic,
                # El consentimiento lo da el trabajador al subir su propia receta; la empresa no lo da por él.
                'acepta_datos_trabajador': False,
                'fecha_receta_subida': timezone.now() if archivo_receta else None,
            })

        if form.is_valid() and not errores_filas and filas_validas:
            with transaction.atomic():
                pedido = form.save()
                for fila in filas_validas:
                    DetallePedidoEmpresa.objects.create(pedido=pedido, **fila)
                # Igual que un cliente particular: primero se paga y después sigue el flujo del pedido.
                PagoPedidoEmpresa.objects.create(
                    pedido=pedido,
                    monto=pedido.total_monto or None,
                    estado='Pendiente de pago',
                )
                pedido.actualizar_estado_recetas()

            request.session[f'empresa_autorizada_{pedido.codigo}'] = True
            correo_ok = notificar_pedido_empresa(
                pedido,
                'Recibimos tu pedido',
                f'Recibimos tu pedido para {len(filas_validas)} trabajador(es). '
                'Para comenzar, realiza el pago por transferencia y sube el comprobante. '
                'Te iremos avisando por este correo cuando avance.',
                request,
            )
            messages.success(
                request,
                f'Pedido empresarial {pedido.codigo} creado con {len(filas_validas)} trabajador(es). '
                + ('Te enviamos un correo con el código. ' if correo_ok else 'Anota el código del pedido: lo necesitarás para consultarlo. ')
                + 'El siguiente paso es realizar el pago por transferencia.',
            )
            return redirect('detalle_pedido_empresa', codigo=pedido.codigo)

        for err in errores_filas:
            messages.error(request, err)
            m = re.match(r'Trabajador #(\d+)', err)
            if m and int(m.group(1)) - 1 < len(filas_ctx):
                filas_ctx[int(m.group(1)) - 1]['error'] = err.split(': ', 1)[-1]
        if filas_ctx:
            filas_conservadas = filas_ctx
            if any(f['modo'] == 'adjunta_empresa' for f in filas_ctx):
                messages.warning(request, 'Conservamos lo que escribiste. Los archivos de receta hay que volver a seleccionarlos.')
    else:
        form = PedidoEmpresarialForm()

    return render(request, 'empresas/crear_pedido.html', {
        'form': form,
        'productos': productos,
        'producto_preseleccionado_id': producto_preseleccionado_id,
        'filas': filas_conservadas,
        'tratamientos_opciones': TRATAMIENTOS,
    })


def detalle_pedido_empresa(request, codigo):
    pedido = get_object_or_404(PedidoEmpresarial, codigo=codigo.upper())
    if not _puede_ver_pedido_empresa(request, pedido):
        messages.error(request, 'Debes ingresar el código y RUT de la empresa para ver este pedido.')
        return redirect('empresas_inicio')

    items = pedido.items.select_related('producto', 'tipo_lente').prefetch_related('garantias')
    return render(request, 'empresas/detalle_pedido.html', {
        'pedido': pedido,
        'items': items,
        'pago': pedido.pago_actual,
    })


def _obtener_pago_pedido(pedido):
    pago = pedido.pago_actual
    if pago is None:
        pago = PagoPedidoEmpresa.objects.create(
            pedido=pedido,
            monto=pedido.total_monto or None,
            estado='Pendiente de pago',
        )
    return pago


def pagar_pedido_empresa(request, codigo):
    """La empresa ve los datos bancarios y sube su comprobante (igual que el cliente particular)."""
    pedido = get_object_or_404(PedidoEmpresarial, codigo=codigo.upper())
    if not _puede_ver_pedido_empresa(request, pedido):
        messages.error(request, 'Debes ingresar el código y RUT de la empresa para ver este pedido.')
        return redirect('empresas_inicio')

    pago = _obtener_pago_pedido(pedido)
    datos_bancarios = DatosBancarios.objects.filter(activo=True).first()
    pedido_cerrado = pedido.estado == 'cancelado'
    puede_enviar = pago.estado in ('Pendiente de pago', 'Rechazado') and not pedido_cerrado

    if request.method == 'POST':
        if pedido_cerrado:
            messages.error(request, 'Este pedido fue cancelado y ya no admite pagos.')
            return redirect('pagar_pedido_empresa', codigo=pedido.codigo)
        if pago.estado == 'Pago confirmado':
            messages.error(request, 'Este pago ya fue confirmado.')
            return redirect('pagar_pedido_empresa', codigo=pedido.codigo)
        if pago.estado == 'Comprobante enviado':
            messages.info(request, 'Tu comprobante ya fue enviado y está siendo revisado por la óptica.')
            return redirect('pagar_pedido_empresa', codigo=pedido.codigo)

        form = ComprobantePagoEmpresaForm(request.POST, request.FILES, instance=pago)
        if form.is_valid():
            pago = form.save(commit=False)
            pago.estado = 'Comprobante enviado'
            pago.observacion = ''
            pago.fecha_revision = None
            pago.revisado_por = None
            pago.save()
            messages.success(request, 'Comprobante enviado. La óptica revisará tu transferencia.')
            return redirect('pagar_pedido_empresa', codigo=pedido.codigo)
    else:
        form = ComprobantePagoEmpresaForm(instance=pago) if puede_enviar else None

    return render(request, 'empresas/pagar_pedido.html', {
        'pedido': pedido,
        'pago': pago,
        'datos_bancarios': datos_bancarios,
        'form': form,
        'puede_enviar': puede_enviar,
        'pedido_cerrado': pedido_cerrado,
    })


def subir_receta_trabajador(request, token_receta):
    detalle = get_object_or_404(
        DetallePedidoEmpresa.objects.select_related('pedido', 'producto', 'tipo_lente'),
        token_receta=token_receta,
    )

    if request.method == 'POST':
        form = SubirRecetaTrabajadorForm(request.POST, request.FILES, instance=detalle)
        if form.is_valid():
            item = form.save(commit=False)
            item.estado_receta = 'recibida'
            item.fecha_receta_subida = timezone.now()
            item.save()
            item.pedido.actualizar_estado_recetas()
            messages.success(request, '¡Tu receta fue recibida correctamente! La óptica la revisará para fabricar tus lentes.')
            return redirect('subir_receta_trabajador', token_receta=detalle.token_receta)
    else:
        form = SubirRecetaTrabajadorForm(instance=detalle)

    return render(request, 'empresas/subir_receta_trabajador.html', {
        'detalle': detalle,
        'pedido': detalle.pedido,
        'form': form,
    })


# ==========================================
# PANEL PERSONAL: PEDIDOS EMPRESARIALES
# ==========================================

# Estados a los que se puede pasar sin pago confirmado; todos los demás exigen el pago primero.
ESTADOS_SIN_PAGO = {'recibido', 'pendiente_pago', 'cancelado'}


@login_required
@permission_required('opticaApp.manage_pedidoempresarial', raise_exception=True)
def panel_empresas_lista(request):
    estado_filtro = request.GET.get('estado', '').strip()
    pedidos = PedidoEmpresarial.objects.prefetch_related('items').all()
    if estado_filtro:
        pedidos = pedidos.filter(estado=estado_filtro)
    return render(request, 'empresas/panel_lista.html', {
        'pedidos': pedidos,
        'estado_filtro': estado_filtro,
        'estados': PedidoEmpresarial.ESTADOS,
    })


@login_required
@permission_required('opticaApp.manage_pedidoempresarial', raise_exception=True)
def panel_empresa_detalle(request, codigo):
    pedido = get_object_or_404(PedidoEmpresarial, codigo=codigo.upper())
    if request.method == 'POST':
        accion = request.POST.get('accion', '')
        if accion == 'cambiar_estado':
            nuevo_estado = request.POST.get('estado', '')
            if nuevo_estado in dict(PedidoEmpresarial.ESTADOS):
                if nuevo_estado == 'entregado' and pedido.estado != 'entregado':
                    messages.error(
                        request,
                        'Para marcar el pedido como Entregado registra la entrega con la firma de quien retira '
                        '(recuadro "Entrega de los lentes").',
                    )
                    return redirect('panel_empresa_detalle', codigo=pedido.codigo)
                if nuevo_estado not in ESTADOS_SIN_PAGO and not pedido.pago_confirmado:
                    messages.error(
                        request,
                        'No se puede avanzar el pedido: todavía no tiene un pago confirmado.',
                    )
                    return redirect('panel_empresa_detalle', codigo=pedido.codigo)
                cambio = pedido.estado != nuevo_estado
                pedido.estado = nuevo_estado
                pedido.save(update_fields=['estado', 'fecha_actualizacion'])
                if cambio:
                    aviso = f'Tu pedido cambió de estado: {pedido.get_estado_display()}.'
                    notificar_pedido_empresa(pedido, pedido.get_estado_display(), aviso, request)
                messages.success(request, f'Estado actualizado a "{pedido.get_estado_display()}".')
        elif accion == 'validar_receta':
            id_detalle = request.POST.get('id_detalle')
            nuevo_est_receta = request.POST.get('estado_receta')
            observacion = request.POST.get('observacion_receta', '').strip()
            item = get_object_or_404(DetallePedidoEmpresa, idDetalle=id_detalle, pedido=pedido)
            if nuevo_est_receta in dict(DetallePedidoEmpresa.ESTADOS_RECETA):
                item.estado_receta = nuevo_est_receta
                item.observacion_receta = observacion
                item.save(update_fields=['estado_receta', 'observacion_receta'])
                messages.success(request, f'Estado de receta de {item.trabajador_nombre} actualizado.')
        return redirect('panel_empresa_detalle', codigo=pedido.codigo)

    items = pedido.items.select_related('producto', 'tipo_lente').prefetch_related('garantias')
    return render(request, 'empresas/panel_detalle.html', {
        'pedido': pedido,
        'pago': pedido.pago_actual,
        'constancia': pedido.constancias.first(),
        'form_entrega': ConstanciaEntregaForm(),
        'items': items,
        'estados': PedidoEmpresarial.ESTADOS,
        'estados_receta': DetallePedidoEmpresa.ESTADOS_RECETA,
    })


@login_required
@permission_required('opticaApp.manage_pedidoempresarial', raise_exception=True)
@require_POST
def panel_empresa_revisar_pago(request, codigo):
    """El personal confirma o rechaza el comprobante de pago del pedido."""
    pedido = get_object_or_404(PedidoEmpresarial, codigo=codigo.upper())
    destino = redirect('panel_empresa_detalle', codigo=pedido.codigo)
    pago = pedido.pago_actual
    accion = request.POST.get('accion')
    observacion = request.POST.get('observacion', '').strip()

    if pago is None or pago.estado != 'Comprobante enviado' or not pago.comprobante:
        messages.error(request, 'Este pedido no tiene un comprobante pendiente de revisión.')
        return destino

    if accion == 'confirmar':
        pago.estado = 'Pago confirmado'
    elif accion == 'rechazar':
        if not observacion:
            messages.error(request, 'Debes indicar el motivo del rechazo.')
            return destino
        pago.estado = 'Rechazado'
    else:
        messages.error(request, 'Acción no válida.')
        return destino

    pago.observacion = observacion
    pago.fecha_revision = timezone.now()
    pago.revisado_por = request.user
    pago.save()

    if pago.estado == 'Pago confirmado':
        pedido.actualizar_estado_recetas()
        notificar_pedido_empresa(
            pedido,
            'Pago confirmado',
            'Confirmamos tu pago. Ya comenzamos a gestionar tu pedido.',
            request,
        )
        messages.success(request, 'El pago fue confirmado. El pedido avanza en su flujo.')
    else:
        notificar_pedido_empresa(
            pedido,
            'Necesitamos un nuevo comprobante',
            f'No pudimos validar tu comprobante. Motivo: {observacion} '
            'Por favor sube un comprobante válido.',
            request,
        )
        messages.success(request, 'El comprobante fue rechazado y se avisó a la empresa.')
    return destino


@login_required
@permission_required('opticaApp.manage_pedidoempresarial', raise_exception=True)
@require_POST
def panel_empresa_registrar_entrega(request, codigo):
    """Entrega de los lentes: quien retira indica su nombre y RUT y firma en pantalla."""
    pedido = get_object_or_404(PedidoEmpresarial, codigo=codigo.upper())
    destino = redirect('panel_empresa_detalle', codigo=pedido.codigo)

    if pedido.estado != 'listo_despacho' or not pedido.pago_confirmado:
        messages.error(request, 'La entrega solo se puede registrar cuando el pedido está "Listo para retiro" y pagado.')
        return destino

    form_entrega = ConstanciaEntregaForm(request.POST)
    if not form_entrega.is_valid():
        messages.error(request, 'No se registró la entrega. ' + form_entrega.errores_en_texto())
        return destino

    with transaction.atomic():
        guardar_constancia(form_entrega, request.user, pedido_empresa=pedido)
        pedido.estado = 'entregado'
        pedido.save(update_fields=['estado', 'fecha_actualizacion'])
        generadas = 0
        for item in pedido.items.select_related('producto'):
            if Garantia.crear_para_detalle_empresa(item):
                generadas += 1

    notificar_pedido_empresa(
        pedido,
        pedido.get_estado_display(),
        'Entregamos tu pedido. Las garantías de tus trabajadores ya están activas.',
        request,
    )
    messages.success(
        request,
        f'Entrega registrada con la firma de quien retira. Se activaron {generadas} garantía(s) para los trabajadores.',
    )
    return destino


# ==========================================
# GARANTÍAS (PÚBLICO Y PANEL PERSONAL)
# ==========================================

def _garantia_autorizada(request, garantia):
    """True si esta persona ya demostró ser la titular (o la empresa) de la garantía."""
    if garantia.codigo in request.session.get('garantias_autorizadas', []):
        return True
    detalle = garantia.detalle_empresa
    if detalle and request.session.get(f'empresa_autorizada_{detalle.pedido.codigo}'):
        return True
    return False


def _autorizar_garantia(request, garantia):
    """Recuerda en la sesión que esta persona puede ver y reclamar esta garantía."""
    autorizadas = request.session.get('garantias_autorizadas', [])
    if garantia.codigo not in autorizadas:
        autorizadas.append(garantia.codigo)
        request.session['garantias_autorizadas'] = autorizadas


def garantias_publico(request):
    # Se pide SIEMPRE un código y el RUT que corresponde a ese código:
    #   - código de la compra del cliente (el de su solicitud o el CNV-... de su convenio) + RUT del cliente
    #   - código de pedido (EMP-...)   + RUT de la empresa
    #   - código de garantía (GAR-...) + RUT del titular (uso interno / respaldo)
    # Con solo el RUT o solo el código no se muestra nada (así nadie puede
    # "adivinar" y ver datos de otras personas).
    codigo = (request.GET.get('codigo') or request.GET.get('q') or '').strip().upper()
    rut_raw = (request.GET.get('rut') or '').strip()
    busco = bool(codigo or rut_raw)
    faltan_datos = busco and not (codigo and rut_raw)
    compra_sin_garantia = ''
    garantias = []

    if codigo:
        base = Garantia.objects.select_related(
            'producto', 'solicitud', 'solicitud_convenio', 'detalle_empresa__pedido'
        ).prefetch_related('reclamos')
        rut_limpio = rut_valido(rut_raw) if rut_raw else None

        if codigo.startswith('GAR-'):
            gar = base.filter(codigo=codigo).first()
            if gar and (_garantia_autorizada(request, gar) or (rut_limpio and gar.titular_rut == rut_limpio)):
                _autorizar_garantia(request, gar)
                garantias = [gar]
        elif codigo.startswith('EMP-'):
            pedido = PedidoEmpresarial.objects.filter(codigo=codigo).first()
            if pedido and (
                request.session.get(f'empresa_autorizada_{pedido.codigo}')
                or (rut_limpio and pedido.empresa_rut == rut_limpio)
            ):
                request.session[f'empresa_autorizada_{pedido.codigo}'] = True
                garantias = list(base.filter(detalle_empresa__pedido=pedido))
        elif rut_limpio:
            # Código de la compra del cliente: el CNV-... de un convenio o el código de seguimiento
            # de una solicitud de particular. Solo vale si el RUT es el del cliente de esa compra.
            compra = (
                SolicitudConvenio.objects.filter(codigo=codigo, cliente__rut=rut_limpio).first()
                or Solicitud.objects.filter(folio=codigo, cliente__rut=rut_limpio).first()
            )
            if compra:
                garantias = list(base.filter(**{
                    'solicitud_convenio' if isinstance(compra, SolicitudConvenio) else 'solicitud': compra
                }))
                for gar in garantias:
                    _autorizar_garantia(request, gar)
                if not garantias:
                    compra_sin_garantia = codigo

    return render(request, 'garantias/publico.html', {
        'codigo': codigo,
        'rut': rut_raw,
        'busco': busco,
        'faltan_datos': faltan_datos,
        'compra_sin_garantia': compra_sin_garantia,
        'garantias': garantias,
    })


def solicitar_reclamo_garantia(request, codigo):
    garantia = get_object_or_404(Garantia, codigo=codigo.upper())
    # Solo puede reclamar quien ya consultó la garantía con su código y RUT.
    if not _garantia_autorizada(request, garantia):
        messages.error(request, 'Primero consulta tu garantía con tu código y RUT para poder ingresar un reclamo.')
        return redirect('garantias_publico')
    if not garantia.esta_vigente:
        messages.error(request, 'Esta garantía no se encuentra vigente para ingresar un reclamo.')
        return redirect('garantias_publico')

    if request.method == 'POST':
        form = ReclamoGarantiaForm(request.POST, request.FILES)
        if form.is_valid():
            reclamo = form.save(commit=False)
            reclamo.garantia = garantia
            reclamo.save()
            if garantia.estado == 'vigente':
                garantia.estado = 'en_reclamo'
                garantia.save(update_fields=['estado'])
            messages.success(
                request,
                f'Reclamo {reclamo.codigo} ingresado correctamente. Nuestro equipo técnico te contactará pronto.',
            )
            return redirect(f'/garantias/?codigo={garantia.codigo}')
    else:
        # El correo y el teléfono ya los dio al pedir sus lentes: se dejan escritos para no pedirlos otra vez.
        origen = garantia.solicitud or garantia.solicitud_convenio
        cliente = getattr(origen, 'cliente', None)
        form = ReclamoGarantiaForm(initial={
            'correo_contacto': getattr(cliente, 'email', '') or '',
            'telefono_contacto': getattr(cliente, 'telefono', '') or '',
        })

    return render(request, 'garantias/reclamo_form.html', {
        'garantia': garantia,
        'form': form,
    })


@login_required
@permission_required('opticaApp.manage_garantia', raise_exception=True)
def panel_garantias(request):
    if request.method == 'POST':
        accion = request.POST.get('accion', '')
        if accion == 'crear_garantia':
            form_garantia = GarantiaManualForm(request.POST)
            if form_garantia.is_valid():
                gar = form_garantia.save()
                messages.success(request, f'Garantía {gar.codigo} registrada correctamente.')
                return redirect('panel_garantias')
        elif accion == 'resolver_reclamo':
            id_reclamo = request.POST.get('id_reclamo')
            reclamo = get_object_or_404(ReclamoGarantia, idReclamo=id_reclamo)
            form_reclamo = ResolverReclamoGarantiaForm(request.POST, instance=reclamo)
            if form_reclamo.is_valid():
                rec = form_reclamo.save(commit=False)
                rec.revisado_por = request.user
                if rec.estado in ('aprobado', 'rechazado', 'resuelto'):
                    rec.fecha_resolucion = timezone.now()
                rec.save()
                if rec.estado in ('aprobado', 'resuelto'):
                    rec.garantia.estado = 'reemplazada'
                    rec.garantia.save(update_fields=['estado'])
                elif rec.estado == 'rechazado' and rec.garantia.estado == 'en_reclamo':
                    rec.garantia.estado = 'vigente'
                    rec.garantia.save(update_fields=['estado'])
                messages.success(request, f'Reclamo {rec.codigo} actualizado.')
                return redirect('panel_garantias')
    else:
        form_garantia = GarantiaManualForm()

    garantias = Garantia.objects.select_related('producto', 'solicitud', 'detalle_empresa__pedido').all()[:50]
    reclamos = ReclamoGarantia.objects.select_related('garantia', 'garantia__producto').all()[:50]

    return render(request, 'garantias/panel_garantias.html', {
        'garantias': garantias,
        'reclamos': reclamos,
        'form_garantia': form_garantia,
        'estados_reclamo': ReclamoGarantia.ESTADOS,
    })
