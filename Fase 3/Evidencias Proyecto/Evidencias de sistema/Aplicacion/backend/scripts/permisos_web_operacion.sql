-- Ejecutar con psql como propietario de las tablas de MOSTO (PostgreSQL 16+).
-- El trabajador de telemetría conserva sus permisos de flota.
BEGIN;
SET LOCAL lock_timeout = '8s';
SELECT pg_advisory_xact_lock(746521903);
DO $$
DECLARE
    item record;
    seq text;
    command text;
    predicate text;
    company text := 'NULLIF(current_setting(''mosto.empresa'', true), '''')::bigint';
    platform text := 'current_setting(''mosto.ambito'', true) = ''plataforma''';
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mosto_web') THEN
        CREATE ROLE mosto_web NOLOGIN NOSUPERUSER NOBYPASSRLS;
    END IF;
    IF EXISTS (SELECT FROM pg_roles WHERE rolname='mosto_web' AND
               (rolsuper OR rolcanlogin OR rolbypassrls OR rolcreaterole)) THEN
        RAISE EXCEPTION 'Revisar el rol mosto_web existente';
    END IF;
    GRANT mosto_web TO mosto_api WITH INHERIT FALSE, SET TRUE;
    GRANT USAGE ON SCHEMA public TO mosto_web;
    FOR item IN SELECT * FROM (VALUES
      ('EMPRESA_CLIENTE','id = @','INSERT UPDATE'),
      ('USUARIO','empresa_id = @','INSERT UPDATE'),
      ('BODEGA','empresa_id = @','INSERT UPDATE'),
      ('USUARIO_BODEGA','bodega_id IN (SELECT id FROM public."BODEGA") AND usuario_id IN (SELECT id FROM public."USUARIO")','INSERT UPDATE DELETE'),
      ('TIPO_MATERIAL_CUBA','catalogo','INSERT UPDATE'), ('CEPA','catalogo','INSERT UPDATE'),
      ('ROL','catalogo','INSERT UPDATE'), ('MODELO_DISPOSITIVO','catalogo','INSERT UPDATE'),
      ('CUBA','bodega_id IN (SELECT id FROM public."BODEGA")','INSERT UPDATE'),
      ('PERFIL_FERMENTACION','bodega_id IN (SELECT id FROM public."BODEGA")','INSERT UPDATE'),
      ('VERSION_PERFIL','perfil_id IN (SELECT id FROM public."PERFIL_FERMENTACION")','INSERT'),
      ('PROCESO_FERMENTACION','cuba_id IN (SELECT id FROM public."CUBA")','INSERT UPDATE'),
      ('DISPOSITIVO','empresa_id = @','INSERT UPDATE'),
      ('ASIGNACION_DISPOSITIVO','dispositivo_id IN (SELECT id FROM public."DISPOSITIVO") AND cuba_id IN (SELECT id FROM public."CUBA")','INSERT UPDATE'),
      ('CREDENCIAL_DISPOSITIVO','dispositivo_id IN (SELECT id FROM public."DISPOSITIVO")','INSERT UPDATE'),
      ('CALIBRACION_DISPOSITIVO','dispositivo_id IN (SELECT id FROM public."DISPOSITIVO")','INSERT UPDATE'),
      ('LECTURA_TELEMETRIA','proceso',''), ('MENSAJE_TELEMETRIA','proceso',''),
      ('RELOJ_PROCESO','proceso',''), ('UMBRAL_FERMENTACION','proceso',''),
      ('TELEMETRIA_ESTADO_NODO','dispositivo_id IN (SELECT id FROM public."DISPOSITIVO")',''),
      ('ESTADO_REGLA','proceso','UPDATE'),
      ('EVENTO_ALERTA','fermentacion_id IN (SELECT id FROM public."PROCESO_FERMENTACION") OR dispositivo_id IN (SELECT id FROM public."DISPOSITIVO")','UPDATE'),
      ('AUDITORIA_ALERTA','alerta_id IN (SELECT id FROM public."EVENTO_ALERTA")','INSERT'),
      ('BITACORA_INTERVENCION','cuba_id IN (SELECT id FROM public."CUBA") OR (cuba_id IS NULL AND usuario_id IN (SELECT id FROM public."USUARIO"))','INSERT'),
      ('INTERVENCION_OPERATIVA','proceso','INSERT UPDATE'),
      ('EVENTO_INTERVENCION','intervencion_id IN (SELECT id FROM public."INTERVENCION_OPERATIVA")','INSERT'),
      ('MEDICION_MANUAL','proceso','INSERT'),
      ('ANULACION_MEDICION','medicion_id IN (SELECT id FROM public."MEDICION_MANUAL")','INSERT'),
      ('AJUSTE_PERFIL_PROCESO','proceso','INSERT')
    ) AS perms(tabla, alcance, acciones) LOOP
        IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid=format('public.%I',item.tabla)::regclass) THEN
            RAISE EXCEPTION 'Se requiere RLS en %', item.tabla;
        END IF;
        predicate := CASE item.alcance WHEN 'catalogo' THEN platform
            WHEN 'proceso' THEN 'fermentacion_id IN (SELECT id FROM public."PROCESO_FERMENTACION")'
            ELSE replace(item.alcance,'@',company) END;
        predicate := '(' || platform || ' OR (' || predicate || '))';
        FOREACH command IN ARRAY string_to_array(trim('SELECT ' || item.acciones),' ') LOOP
            EXECUTE format('GRANT %s ON public.%I TO mosto_web',command,item.tabla);
            EXECUTE format('DROP POLICY IF EXISTS %I ON public.%I','mosto_web_'||lower(command),item.tabla);
            EXECUTE format('CREATE POLICY %I ON public.%I FOR %s TO mosto_web %s (%s)',
                 'mosto_web_'||lower(command),item.tabla,command,
                 CASE WHEN command='INSERT' THEN 'WITH CHECK' ELSE 'USING' END,
                 CASE WHEN command='SELECT' AND item.alcance='catalogo' THEN 'true' ELSE predicate END);
        END LOOP;
        IF item.acciones LIKE '%INSERT%' THEN
            seq := pg_get_serial_sequence(format('public.%I',item.tabla),'id');
            IF seq IS NOT NULL THEN EXECUTE format('GRANT USAGE ON SEQUENCE %s TO mosto_web',seq); END IF;
        END IF;
    END LOOP;
END $$;
INSERT INTO public."ROL" (codigo,descripcion) VALUES ('lector','Consulta de bodega') ON CONFLICT (codigo) DO NOTHING;
COMMIT;
