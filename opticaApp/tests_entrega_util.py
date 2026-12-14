from opticaApp.tests_convenios_cuotas import firma_png


def datos_entrega(nombre='Rosa Pérez', rut='16482915-4', **extra):
    """Lo que envía el recuadro de entrega: quién retira, su RUT y su firma."""
    datos = {
        'accion': 'registrar_entrega',
        'receptor_nombre': nombre,
        'receptor_rut': rut,
        'observacion': 'Cédula verificada',
        'firma_data': firma_png(),
    }
    datos.update(extra)
    return datos
