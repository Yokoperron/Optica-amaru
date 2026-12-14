/* Cuadro para firmar la recepción de los lentes (con el dedo o el mouse). */
(function () {
    document.querySelectorAll('[data-firma-entrega]').forEach(function (formulario) {
        var lienzo = formulario.querySelector('canvas');
        var campo = formulario.querySelector('input[name="firma_data"]');
        var borrar = formulario.querySelector('[data-firma-borrar]');
        var aviso = formulario.querySelector('[data-firma-aviso]');
        if (!lienzo || !campo) return;

        var ctx = lienzo.getContext('2d');
        var dibujando = false;
        var hayTrazo = false;
        ctx.lineWidth = 3;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.strokeStyle = '#0f1b33';

        function punto(e) {
            var r = lienzo.getBoundingClientRect();
            return { x: (e.clientX - r.left) * lienzo.width / r.width, y: (e.clientY - r.top) * lienzo.height / r.height };
        }
        lienzo.addEventListener('pointerdown', function (e) {
            dibujando = true;
            lienzo.setPointerCapture(e.pointerId);
            var p = punto(e);
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(p.x + 0.1, p.y + 0.1);
            ctx.stroke();
            hayTrazo = true;
        });
        lienzo.addEventListener('pointermove', function (e) {
            if (!dibujando) return;
            var p = punto(e);
            ctx.lineTo(p.x, p.y);
            ctx.stroke();
        });
        function terminar() {
            dibujando = false;
            campo.value = hayTrazo ? lienzo.toDataURL('image/png') : '';
            if (hayTrazo && aviso) aviso.classList.add('d-none');
        }
        lienzo.addEventListener('pointerup', terminar);
        lienzo.addEventListener('pointercancel', terminar);

        if (borrar) {
            borrar.addEventListener('click', function () {
                ctx.clearRect(0, 0, lienzo.width, lienzo.height);
                hayTrazo = false;
                campo.value = '';
            });
        }

        formulario.addEventListener('submit', function (e) {
            if (!campo.value) {
                e.preventDefault();
                if (aviso) aviso.classList.remove('d-none');
                return;
            }
            if (formulario.hasAttribute('data-confirmar') && !window.confirm(formulario.getAttribute('data-confirmar'))) {
                e.preventDefault();
            }
        });
    });
})();
