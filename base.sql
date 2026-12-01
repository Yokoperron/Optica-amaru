
-- ========================================================
-- DATOS FICTICIOS DE EJEMPLO PARA OPTICA AMARU
-- ========================================================

START TRANSACTION;

-- ========================================================
-- 1. TIPOS DE LENTE (IDs 1 al 7)
-- ========================================================

INSERT INTO `opticaapp_tipolente`
(`idTipoLente`, `nombre`, `slug`, `descripcion`, `icono`, `orden`, `activo`)
VALUES
(1, 'Lentes de lectura', 'lentes-de-lectura', 'Lentes para lectura y visión cercana.', 'glasses', 1, 1),
(2, 'Lentes para ver de lejos', 'lentes-para-ver-de-lejos', 'Lentes para corregir la visión lejana.', 'glasses', 2, 1),
(3, 'Multifocales', 'multifocales', 'Lentes para distintas distancias.', 'glasses', 3, 1),
(4, 'Renovación con receta', 'renovacion-con-receta', 'Renovación de lentes con receta óptica.', 'glasses', 4, 1),
(5, 'Solo cambio de cristales', 'solo-cambio-de-cristales', 'Cambio de cristales conservando el marco.', 'glasses', 5, 1),
(6, 'Lentes de seguridad', 'lentes-de-seguridad', 'Lentes de protección ocular.', 'shield', 6, 1),
(7, 'Otros', 'otros', 'Otros tipos de lentes.', 'glasses', 7, 1);


-- ========================================================
-- 2. ESTADOS (IDs 1 al 6)
-- ========================================================

INSERT INTO `opticaapp_estado`
(`idEstado`, `nombre`, `orden`)
VALUES
(1, 'Recibida', 1),
(2, 'En revisión', 2),
(3, 'En taller', 3),
(4, 'Control de calidad', 4),
(5, 'Lista para retiro', 5),
(6, 'Entregada', 6);


-- ========================================================
-- 3. CLIENTES (IDs 1 al 8)
-- ========================================================

INSERT INTO `opticaapp_cliente`
(`idCliente`, `rut`, `nombre`, `contacto`, `telefono`, `email`, `acepta_datos`)
VALUES
(1, '16482915-4', 'Carlos Rojas Muñoz', 'WhatsApp', '+56 9 5551 0101', '', 1),
(2, '12345678-5', 'María Fernanda Soto', 'Llamada', '+56 9 5551 0102', '', 1),
(3, '9876543-3', 'Jorge Pinto Alarcón', 'Correo', '', 'jpinto@correo.cl', 1),
(4, '18765432-7', 'Ana Belén Torres', 'WhatsApp', '+56 9 5551 0104', 'ana.torres@correo.cl', 1),
(5, '14234567-6', 'Luis Cárcamo Díaz', 'Llamada', '+56 9 5551 0105', '', 1),
(6, '20111222-2', 'Valentina Araya Pérez', 'WhatsApp', '+56 9 5551 0106', 'vale.araya@correo.cl', 1),
(7, '11222333-9', 'Héctor Vidal Rivas', 'Llamada', '+56 9 5551 0107', '', 1),
(8, '15333444-7', 'Camila Núñez Leiva', 'Correo', '', 'camila.nunez@correo.cl', 1);


-- ========================================================
-- 4. SOLICITUDES (IDs 1 al 9)
-- ========================================================

INSERT INTO `opticaapp_solicitud`
(
    `idSolicitud`,
    `folio`,
    `marco_personalizado`,
    `receta`,
    `filtro_azul`,
    `indicaciones`,
    `fecha_creacion`,
    `fecha_entrega`,
    `direccion`,
    `comuna`,
    `ciudad`,
    `referencia`,
    `cliente_id`,
    `estado_id`,
    `producto_id`,
    `tipo_id`
)
VALUES

(1, 'AMR-4F7K2Q', '', '', 1,
 'Marco liviano, uso diario en el computador',
 '2026-10-20 15:10:00', '2026-10-28',
 'Av. Balmaceda 123', 'Centro', 'Calama', 'Casa azul',
 1, 2, NULL, 1),

(2, 'AMR-9HX3MD', '', '', 0,
 '',
 '2026-10-15 11:30:00', '2026-10-24',
 'Av. Granaderos 456', 'Centro', 'Calama', 'Frente a la plaza',
 2, 3, NULL, 2),

(3, 'AMR-T6WN8B', '', '', 0,
 'Necesita examen de la vista',
 '2026-10-21 09:05:00', '2026-10-27',
 'Pasaje Norte 789', 'Villa Ayquina', 'Calama', 'Portón negro',
 3, 1, NULL, 3),

(4, 'AMR-C2PL5R', '', '', 1,
 '',
 '2026-10-12 17:45:00', '2026-10-23',
 'Av. Central 321', 'Centro', 'Calama', 'Local comercial',
 4, 5, NULL, 4),

(5, 'AMR-E8VZ4K', '', '', 0,
 'Cambiar cristales del marco actual',
 '2026-10-05 10:20:00', '2026-10-14',
 'Calle Sur 654', 'Topater', 'Calama', 'Casa esquina',
 5, 6, NULL, 5),

(6, 'AMR-J3QS7Y', '', '', 1,
 '',
 '2026-10-14 12:00:00', '2026-10-22',
 'Av. Independencia 987', 'Centro', 'Calama', 'Edificio blanco',
 6, 4, NULL, 1),

(7, 'AMR-M5DA9X', '', '', 0,
 '',
 '2026-10-10 16:40:00', '2026-10-19',
 'Calle Oriente 147', 'Villa Ayquina', 'Calama', 'Casa de dos pisos',
 7, 3, NULL, 2),

(8, 'AMR-R7BK3N', '', '', 0,
 'Quiere el mismo marco',
 '2026-10-21 08:15:00', '2026-10-29',
 'Av. Poniente 258', 'Centro', 'Calama', 'Cerca del colegio',
 8, 2, NULL, 4),

(9, 'AMR-Y4HC6T', '', '', 0,
 '',
 '2026-09-10 10:00:00', '2026-09-17',
 'Calle Norte 369', 'Topater', 'Calama', 'Casa blanca',
 1, 6, NULL, 5);

COMMIT;

-- ========================================================
-- FIN DE DATOS FICTICIOS
-- ========================================================
