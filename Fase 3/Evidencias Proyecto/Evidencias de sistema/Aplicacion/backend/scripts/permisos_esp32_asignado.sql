-- Run as the table owner after provisioning the reusable ESP32 in this installation.
-- The telemetry role may register a wall clock only for its assigned open lot.
BEGIN;
SET LOCAL lock_timeout = '8s';
DO $$
DECLARE
    device bigint;
    company bigint;
    policy text;
    tank_scope text;
    process_scope text;
    clause text;
    item record;
BEGIN
    SELECT d.id, d.empresa_id INTO STRICT device, company
    FROM public."DISPOSITIVO" d JOIN public."CALIBRACION_DISPOSITIVO" c ON c.dispositivo_id=d.id
    WHERE d.id=27 AND d.origen='simulado' AND d.firmware_version='mosto-esp32-demo-1'
      AND c.version=d.firmware_version AND c.metodo='synthetic_identity' AND c.revocada_en IS NULL;
    policy := 'esp32_asignado_' || device;
    tank_scope := format('(SELECT a.cuba_id FROM public."ASIGNACION_DISPOSITIVO" a
        JOIN public."CUBA" t ON t.id=a.cuba_id JOIN public."BODEGA" b ON b.id=t.bodega_id
        WHERE a.dispositivo_id=%s AND a.activo AND b.empresa_id=%s)', device, company);
    process_scope := format('(SELECT p.id FROM public."PROCESO_FERMENTACION" p
        WHERE p.cuba_id IN %s AND p.fecha_real_fin IS NULL AND p.estado IN (''en_proceso'',''detenida''))', tank_scope);

    -- The reading trigger registers the wall clock on the first sample using an upsert.
    IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid='public."RELOJ_PROCESO"'::regclass) THEN
        RAISE EXCEPTION 'RELOJ_PROCESO requiere seguridad por fila';
    END IF;
    GRANT INSERT (fermentacion_id, clave), UPDATE (clave) ON public."RELOJ_PROCESO" TO mosto_api;

    FOR item IN SELECT * FROM (VALUES
        ('RELOJ_PROCESO','INSERT',format('fermentacion_id IN %s AND clave=jsonb_build_array(NULL,NULL,NULL)::text', process_scope)),
        ('RELOJ_PROCESO','UPDATE',format('fermentacion_id IN %s AND clave=jsonb_build_array(NULL,NULL,NULL)::text', process_scope)),
        ('DISPOSITIVO','UPDATE',format('id=%s AND empresa_id=%s AND origen=''simulado''', device, company)),
        ('CREDENCIAL_DISPOSITIVO','SELECT',format('dispositivo_id=%s', device)),
        ('CUBA','UPDATE',format('id IN (SELECT cuba_id FROM public."ASIGNACION_DISPOSITIVO" WHERE dispositivo_id=%s AND activo) AND bodega_id IN (SELECT id FROM public."BODEGA" WHERE empresa_id=%s)', device, company)),
        ('LECTURA_TELEMETRIA','INSERT',format('dispositivo_id=%s AND origen_dato=''v2_simulado'' AND fermentacion_id IN %s', device, process_scope)),
        ('MENSAJE_TELEMETRIA','INSERT',format('dispositivo_id=%s AND origen=''simulado'' AND fermentacion_id IN %s', device, process_scope)),
        ('ESTADO_REGLA','INSERT',format('fermentacion_id IN %s', process_scope)),
        ('ESTADO_REGLA','UPDATE',format('fermentacion_id IN %s', process_scope)),
        ('EVENTO_ALERTA','INSERT',format('fermentacion_id IN %s', process_scope)),
        ('EVENTO_ALERTA','UPDATE',format('fermentacion_id IN %s', process_scope)),
        ('AUDITORIA_ALERTA','INSERT',format('alerta_id IN (SELECT id FROM public."EVENTO_ALERTA" WHERE fermentacion_id IN %s)', process_scope))
    ) AS perms(tabla, accion, filtro) LOOP
        clause := CASE WHEN item.accion='INSERT' THEN 'WITH CHECK' ELSE 'USING' END;
        EXECUTE format('DROP POLICY IF EXISTS %I ON public.%I', policy || lower(item.accion), item.tabla);
        EXECUTE format('CREATE POLICY %I ON public.%I FOR %s TO mosto_api %s (%s)',
            policy || lower(item.accion), item.tabla, item.accion, clause, item.filtro);
    END LOOP;
END $$;
COMMIT;
