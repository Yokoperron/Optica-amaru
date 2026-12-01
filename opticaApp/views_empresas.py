from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from opticaApp.forms import rut_valido
from opticaApp.forms_empresas import (
    GarantiaManualForm,
    PedidoEmpresarialForm,
    ReclamoGarantiaForm,
    ResolverReclamoGarantiaForm,
    SubirRecetaTrabajadorForm,
)
from opticaApp.models import (
    DetallePedidoEmpresa,
    Garantia,
    PedidoEmpresarial,
    ProductoLente,
    ReclamoGarantia,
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
            archivo_receta = request.FILES.get(f'receta_{idx}')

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

            if modo == 'adjunta_empresa' and not archivo_receta:
                errores_filas.append(
                    f'Trabajador #{idx + 1} ({nombre_t}): elegiste adjuntar la receta ahora, pero no seleccionaste archivo.'
                )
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
                'precio_unitario': producto_obj.precio,
                'modo_receta': modo,
                'estado_receta': estado_receta,
                'receta': archivo_receta,
                'indicaciones_opticas': indic,
                'acepta_datos_trabajador': bool(archivo_receta),
                'fecha_receta_subida': timezone.now() if archivo_receta else None,
            })

        if form.is_valid() and not errores_filas and filas_validas:
            with transaction.atomic():
                pedido = form.save()
                for fila in filas_validas:
                    DetallePedidoEmpresa.objects.create(pedido=pedido, **fila)
                pedido.actualizar_estado_recetas()

            request.session[f'empresa_autorizada_{pedido.codigo}'] = True
            messages.success(
                request,
                f'Pedido empresarial {pedido.codigo} creado con {len(filas_validas)} trabajador(es).',
            )
            return redirect('detalle_pedido_empresa', codigo=pedido.codigo)

        for err in errores_filas:
            messages.error(request, err)
    else:
        form = PedidoEmpresarialForm()

    return render(request, 'empresas/crear_pedido.html', {
        'form': form,
        'productos': productos,
        'producto_preseleccionado_id': producto_preseleccionado_id,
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
                pedido.estado = nuevo_estado
                pedido.save(update_fields=['estado', 'fecha_actualizacion'])
                if nuevo_estado == 'entregado':
                    generadas = 0
                    for item in pedido.items.select_related('producto'):
                        gar = Garantia.crear_para_detalle_empresa(item)
                        if gar:
                            generadas += 1
                    messages.success(
                        request,
                        f'Pedido marcado como entregado. Se activaron {generadas} garantía(s) para los trabajadores.',
                    )
                else:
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
        'items': items,
        'estados': PedidoEmpresarial.ESTADOS,
        'estados_receta': DetallePedidoEmpresa.ESTADOS_RECETA,
    })


# ==========================================
# GARANTÍAS (PÚBLICO Y PANEL PERSONAL)
# ==========================================

def garantias_publico(request):
    consulta = request.GET.get('q', '').strip()
    garantias = []
    busco = bool(consulta)

    if consulta:
        q_upper = consulta.upper()
        rut_limpio = rut_valido(consulta)
        filtro = (
            Q(codigo__iexact=q_upper)
            | Q(solicitud__folio__iexact=q_upper)
            | Q(solicitud_convenio__codigo__iexact=q_upper)
            | Q(detalle_empresa__pedido__codigo__iexact=q_upper)
        )
        if rut_limpio:
            filtro |= Q(titular_rut=rut_limpio)
        else:
            filtro |= Q(titular_rut__iexact=consulta)
        garantias = Garantia.objects.filter(filtro).select_related(
            'producto', 'solicitud', 'solicitud_convenio', 'detalle_empresa__pedido'
        ).prefetch_related('reclamos')

    return render(request, 'garantias/publico.html', {
        'consulta': consulta,
        'busco': busco,
        'garantias': garantias,
    })


def solicitar_reclamo_garantia(request, codigo):
    garantia = get_object_or_404(Garantia, codigo=codigo.upper())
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
            return redirect(f'/garantias/?q={garantia.codigo}')
    else:
        form = ReclamoGarantiaForm()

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
