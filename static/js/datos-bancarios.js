/* Botones para copiar los datos bancarios (pago de pedidos empresariales). */
        (function () {
            function copiarConFallback(texto) {
                if (navigator.clipboard && window.isSecureContext) {
                    return navigator.clipboard.writeText(texto).catch(function () {
                        return copiarTextarea(texto);
                    });
                }
                return copiarTextarea(texto);
            }

            function copiarTextarea(texto) {
                return new Promise(function (resolve, reject) {
                    var textarea = document.createElement('textarea');
                    textarea.value = texto;
                    textarea.setAttribute('readonly', '');
                    textarea.style.position = 'fixed';
                    textarea.style.top = '-9999px';
                    textarea.style.opacity = '0';
                    document.body.appendChild(textarea);
                    textarea.select();
                    textarea.setSelectionRange(0, texto.length);
                    var ok = false;
                    try {
                        ok = document.execCommand('copy');
                    } catch (e) {
                        ok = false;
                    }
                    document.body.removeChild(textarea);
                    if (ok) resolve();
                    else reject();
                });
            }

            document.querySelectorAll('.btn-copiar').forEach(function (btn) {
                btn.addEventListener('click', function () {
                    var target = document.getElementById(btn.getAttribute('data-copy-target'));
                    if (!target) return;
                    var textoOriginal = btn.textContent;
                    copiarConFallback(target.textContent.trim()).then(function () {
                        btn.textContent = '¡Copiado!';
                        setTimeout(function () {
                            btn.textContent = textoOriginal;
                        }, 1800);
                    });
                });
            });

            var btnTodos = document.getElementById('btn-copiar-todos-datos');
            var bloque = document.getElementById('bloque-datos-bancarios');
            if (btnTodos && bloque) {
                var timerTodos = null;
                btnTodos.addEventListener('click', function () {
                    var lineas = [
                        bloque.getAttribute('data-titular') || '',
                        'RUT: ' + (bloque.getAttribute('data-rut') || ''),
                        'Banco: ' + (bloque.getAttribute('data-banco') || ''),
                        'Tipo de cuenta: ' + (bloque.getAttribute('data-tipo-cuenta') || ''),
                        'Número de cuenta: ' + (bloque.getAttribute('data-numero-cuenta') || ''),
                        'Correo: ' + (bloque.getAttribute('data-correo') || '')
                    ];
                    var textoCompleto = lineas.join('\n');
                    var textoOriginal = 'Copiar todos los datos';

                    copiarConFallback(textoCompleto).then(function () {
                        clearTimeout(timerTodos);
                        btnTodos.textContent = '✓ ¡Datos bancarios copiados!';
                        btnTodos.classList.add('is-copied');
                        timerTodos = setTimeout(function () {
                            btnTodos.textContent = textoOriginal;
                            btnTodos.classList.remove('is-copied');
                        }, 2200);
                    }).catch(function () {
                        btnTodos.textContent = 'No se pudo copiar';
                        setTimeout(function () {
                            btnTodos.textContent = textoOriginal;
                        }, 2200);
                    });
                });
            }
        })();
    