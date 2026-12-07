-- Aplicar una vez como propietario en la instalación operativa.
-- Empresa 5: incluye las tres bodegas de la presentación.
BEGIN;
SET LOCAL lock_timeout = '8s';

CREATE OR REPLACE VIEW public.mosto_esp32_fijos WITH (security_invoker=true) AS
SELECT d.id AS dispositivo_id, a.cuba_id
FROM public."DISPOSITIVO" d
JOIN public."ASIGNACION_DISPOSITIVO" a ON a.dispositivo_id=d.id AND a.activo
JOIN public."CUBA" c ON c.id=a.cuba_id
JOIN public."BODEGA" b ON b.id=c.bodega_id AND b.empresa_id=d.empresa_id
JOIN public."CALIBRACION_DISPOSITIVO" k ON k.dispositivo_id=d.id
WHERE d.empresa_id=5 AND d.origen='simulado' AND d.estado='activo'
  AND k.version='mosto-esp32-demo-1' AND k.metodo='synthetic_identity' AND k.revocada_en IS NULL;

CREATE OR REPLACE VIEW public.mosto_lotes_esp32_fijos WITH (security_invoker=true) AS
SELECT e.dispositivo_id, p.id AS fermentacion_id
FROM public.mosto_esp32_fijos e JOIN public."PROCESO_FERMENTACION" p ON p.cuba_id=e.cuba_id
WHERE p.fecha_real_fin IS NULL AND p.estado IN ('en_proceso','detenida');
GRANT SELECT ON public.mosto_esp32_fijos, public.mosto_lotes_esp32_fijos TO mosto_api;
GRANT INSERT (fermentacion_id, clave), UPDATE (clave) ON public."RELOJ_PROCESO" TO mosto_api;
DO $$
DECLARE
    lots text := 'fermentacion_id IN (SELECT fermentacion_id FROM public.mosto_lotes_esp32_fijos)';
    pair text := '(dispositivo_id,fermentacion_id) IN (SELECT dispositivo_id,fermentacion_id FROM public.mosto_lotes_esp32_fijos)';
    clk text;
    item record;
BEGIN
    clk := lots || ' AND clave=jsonb_build_array(NULL,NULL,NULL)::text';
    FOR item IN SELECT * FROM (VALUES
        ('RELOJ_PROCESO','INSERT',clk), ('RELOJ_PROCESO','UPDATE',clk),
        ('DISPOSITIVO','UPDATE','id IN (SELECT dispositivo_id FROM public.mosto_esp32_fijos)'),
        ('CREDENCIAL_DISPOSITIVO','SELECT','dispositivo_id IN (SELECT dispositivo_id FROM public.mosto_esp32_fijos)'),
        ('CUBA','UPDATE','id IN (SELECT cuba_id FROM public.mosto_esp32_fijos)'),
        ('LECTURA_TELEMETRIA','INSERT',pair || ' AND origen_dato=''v2_simulado'''),
        ('MENSAJE_TELEMETRIA','INSERT',pair || ' AND origen=''simulado'''),
        ('ESTADO_REGLA','INSERT',lots), ('ESTADO_REGLA','UPDATE',lots),
        ('EVENTO_ALERTA','INSERT',lots), ('EVENTO_ALERTA','UPDATE',lots),
        ('AUDITORIA_ALERTA','INSERT','alerta_id IN (SELECT id FROM public."EVENTO_ALERTA" WHERE ' || lots || ')')
    ) AS perms(tabla, accion, filtro) LOOP
        IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid=format('public.%I',item.tabla)::regclass) THEN
            RAISE EXCEPTION 'Se requiere seguridad por fila en %', item.tabla;
        END IF;
        EXECUTE format('DROP POLICY IF EXISTS %I ON public.%I', 'esp32_fijos_' || lower(item.accion), item.tabla);
        EXECUTE format('CREATE POLICY %I ON public.%I FOR %s TO mosto_api %s (%s)',
            'esp32_fijos_' || lower(item.accion), item.tabla, item.accion,
            CASE WHEN item.accion='INSERT' THEN 'WITH CHECK' ELSE 'USING' END, item.filtro);
    END LOOP;
END $$;
COMMIT;
