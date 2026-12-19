-- =============================================================================
-- ACTUALIZAR TOLERANCIAS EN asistencia_config (INGRESO 10 MIN / REFRIGERIO 10 MIN)
-- =============================================================================
-- Ejecutar en MySQL de producción (base radian_asistencias).
--   * TOLERANCIA_INGRESO_MIN    = 10  (pasadas las 8:10 am cuenta como Tardanza 'T')
--   * TOLERANCIA_REFRIGERIO_MIN = 10  (pasados 70 min de refrigerio suma exceso a
--                                      Tardanza y marca 'T' en planilla)
-- El servidor relee asistencia_config cada 60 segundos sin reiniciar.
-- =============================================================================

INSERT INTO asistencia_config (clave, valor, descripcion, actualizado_en)
VALUES
  ('TOLERANCIA_INGRESO_MIN',    '10', 'Minutos de gracia al ingreso antes de contar tardanza', NOW()),
  ('TOLERANCIA_REFRIGERIO_MIN', '10', 'Minutos de gracia sobre el refrigerio programado antes de sumar exceso a tardanza', NOW())
ON DUPLICATE KEY UPDATE
    valor = VALUES(valor),
    descripcion = VALUES(descripcion),
    actualizado_en = NOW();

SELECT clave, valor, descripcion
  FROM asistencia_config
 WHERE clave IN ('TOLERANCIA_INGRESO_MIN', 'TOLERANCIA_REFRIGERIO_MIN');
