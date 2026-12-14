"""Tratamientos opcionales del lente (además del filtro de luz azul).

Se guardan como una lista de códigos separados por coma (por ejemplo "fotocromatico,antirreflejo")
en el campo `tratamientos` de la solicitud. No cambian el precio: son una preferencia del cliente
y la óptica confirma el valor aparte.
"""
TRATAMIENTOS = [
    ('fotocromatico', 'Fotocromático (se oscurece con el sol)'),
    ('antirreflejo', 'Antirreflejo'),
    ('polarizado', 'Polarizado'),
    ('resistente_rayaduras', 'Resistente a rayaduras'),
]
_NOMBRES = dict(TRATAMIENTOS)


def codigos_a_texto(codigos):
    """Lista de códigos -> texto para guardar. Descarta lo que no sea una opción válida."""
    return ','.join(c for c in (codigos or []) if c in _NOMBRES)


def texto_a_codigos(texto):
    return [c for c in (texto or '').split(',') if c in _NOMBRES]


class TratamientosMixin:
    """Para los modelos que tienen `tratamientos` y `filtro_azul`."""

    @property
    def tratamientos_lista(self):
        return [_NOMBRES[c] for c in texto_a_codigos(self.tratamientos)]

    @property
    def lente_extras(self):
        """Todo lo que se agrega al lente, en palabras: filtro azul + tratamientos."""
        extras = ['Filtro de luz azul'] if self.filtro_azul else []
        return extras + self.tratamientos_lista
