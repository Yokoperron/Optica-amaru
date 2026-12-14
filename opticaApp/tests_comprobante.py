from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from opticaApp.forms import ComprobantePagoForm


class ComprobantePagoFormTests(SimpleTestCase):
    def _form(self, nombre):
        archivo = SimpleUploadedFile(nombre, b'%PDF-1.4 prueba', content_type='application/pdf')
        return ComprobantePagoForm(data={'fecha_transferencia': '2026-12-13'}, files={'comprobante': archivo})

    def test_nombre_de_archivo_muy_largo_da_un_aviso_y_no_un_error(self):
        form = self._form('comprobante-' + 'x' * 150 + '.pdf')
        self.assertFalse(form.is_valid())          # antes: KeyError 'max_length'
        self.assertIn('demasiado largo', form.errors['comprobante'][0])

    def test_sin_archivo_sigue_pidiendo_el_comprobante(self):
        form = ComprobantePagoForm(data={'fecha_transferencia': '2026-12-13'}, files={})
        self.assertFalse(form.is_valid())
        self.assertIn('Debes adjuntar tu comprobante', form.errors['comprobante'][0])

    def test_nombre_normal_es_valido(self):
        self.assertTrue(self._form('comprobante.pdf').is_valid())
