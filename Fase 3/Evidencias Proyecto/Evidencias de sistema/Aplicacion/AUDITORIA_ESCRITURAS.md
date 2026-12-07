# Auditoría de escrituras de MOSTO

Fase 3 · Informe del 7 de diciembre de 2026 · Aplicación operativa y controles condicionales de demostración.

## Resultado

42 de 42 filas de acciones o variantes tuvieron una respuesta satisfactoria con escritura observada en el ensayo local. La mediana más alta fue **Cargar desviación**, 553,9 ms (n = 1). Las acciones compartidas entre dos pantallas figuran juntas.

## Cómo interpretar los resultados

Cada fila identifica el control que confirma el cambio, su propósito y la ruta API bajo `/api/`. **API** es la mediana del tiempo de petición completa en FastAPI con PostgreSQL 16 local en Docker. **n** cuenta respuestas 2xx en las que se observó SQL de escritura. La columna **Firefox** es la mediana HTTP desde el navegador en un ensayo independiente con SQLite, cuando hubo una petición desde la interfaz. El guion largo de navegador se detuvo inicialmente en una aserción de interfaz y se ejecutó un recorrido focalizado. Un guion (—) indica ausencia de medición de navegador. Las dos columnas usan bases diferentes y excluyen el tiempo que tarda una persona en completar el formulario.

Consulté el catálogo de Supabase en modo lectura para contrastar los nombres de tablas. La prueba de escritura utilizó bases desechables. La latencia de la instalación remota con sus permisos RLS y el tiempo hasta el repintado de la pantalla quedan sin medir. Con una sola muestra el valor es orientativo.


## Dashboard

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Registrar cuba → Guardar cuba | Incorpora un recipiente con capacidad, ubicación, material y estado. | `POST cubas` | Verificada | 25,7 (5) | 27,1 | `CUBA` |

## Detalle de cuba

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Cambiar estado operativo | Controla la disponibilidad del recipiente. | `PATCH cubas/{id}/estado` | Verificada | 23,9 (3) | 45,2 | `CUBA` |
| Confirmar e iniciar | Abre el lote con su perfil, volumen, duración y °Brix de partida. | `POST procesos/iniciar` | Verificada | 49,1 (7) | 69,8 | `CUBA`, `PROCESO_FERMENTACION`, `VERSION_PERFIL` |
| Confirmar cierre y liberar cuba | Conserva el resultado del lote y libera la cuba. | `PATCH procesos/{id}/finalizar` | Verificada | 52,2 (10) | 61,3 | `AUDITORIA_ALERTA`, `CUBA`, `ESTADO_REGLA`, `EVENTO_ALERTA`, `PROCESO_FERMENTACION` |
| Cargar desviación | Inyecta un escenario de demostración. Acceso restringido al modo demo compatible. | `POST cubas/{id}/simular-anomalia` | Verificada | 553,9 (1) | — | `EVENTO_ALERTA`, `LECTURA_TELEMETRIA` |
| Cargar evolución normal | Carga muestras de recuperación en la demo compatible. | `POST cubas/{id}/restaurar-normalidad` | Verificada | 99,5 (1) | — | `EVENTO_ALERTA`, `LECTURA_TELEMETRIA` |

## Detalle de cuba y Auditoría de alertas (ficha de evidencia)

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Guardar medición | Registra variable, valor, unidad, instrumento y contexto del lote. | `POST mediciones-manuales` | Verificada | 43,4 (12) | — | `BITACORA_INTERVENCION`, `MEDICION_MANUAL` |
| Guardar anulación | Documenta el motivo y conserva la medición original. | `POST mediciones-manuales/{id}/anular` | Verificada | 46,5 (3) | — | `ANULACION_MEDICION`, `BITACORA_INTERVENCION` |
| Guardar propuesta | Propone una intervención vinculada al lote o alerta. | `POST intervenciones` | Verificada | 56,2 (24) | — | `BITACORA_INTERVENCION`, `EVENTO_INTERVENCION`, `INTERVENCION_OPERATIVA` |
| Guardar avance | Registra ejecución, seguimiento, cierre o cancelación según la transición permitida. | `POST intervenciones/{id}/eventos` | Verificada | 65,1 (11) | — | `BITACORA_INTERVENCION`, `EVENTO_INTERVENCION`, `INTERVENCION_OPERATIVA` |

## Auditoría de alertas

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Atender incidencia | Identifica al responsable y deja constancia de la atención. | `PATCH alertas/{id}/atender` | Verificada | 64,2 (2) | — | `AUDITORIA_ALERTA`, `EVENTO_ALERTA` |
| Guardar nota | Añade una nota vinculada a la incidencia. | `POST bitacora` | Verificada | 42,3 (1) | — | `BITACORA_INTERVENCION` |
| Resolver incidencia | Cierra la gestión humana con una nota y deja trazabilidad. | `PATCH alertas/{id}/resolver` | Verificada | 55,1 (1) | — | `AUDITORIA_ALERTA`, `BITACORA_INTERVENCION`, `EVENTO_ALERTA` |

## Bitácora

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Registrar entrada | Guarda una observación o intervención de bodega, con dosis cuando corresponde. | `POST bitacora` | Verificada | 43,5 (5) | — | `BITACORA_INTERVENCION` |

## Dispositivos IoT (equipos gestionables)

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Guardar equipo | Actualiza firmware o estado administrativo. Puede cerrar la asignación si corresponde. | `PATCH dispositivos/{id}` | Verificada | 49,3 (2) | — | `ASIGNACION_DISPOSITIVO`, `DISPOSITIVO` |
| Confirmar asignación | Asocia el equipo libre a la cuba seleccionada. | `POST dispositivos/vincular` | Verificada | 49,5 (2) | — | `ASIGNACION_DISPOSITIVO` |
| Confirmar desvinculación | Cierra la asignación conservando su historial. | `POST dispositivos/desvincular` | Verificada | 77,9 (2) | — | `ASIGNACION_DISPOSITIVO` |

## Perfil y umbrales

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Crear perfil | Define la configuración de fermentación y registra su versión inicial. | `POST perfiles` | Verificada | 43,0 (2) | — | `PERFIL_FERMENTACION`, `VERSION_PERFIL` |
| Guardar cambios | Actualiza los umbrales y conserva una nueva versión. | `PUT perfiles/{id}` | Verificada | 44,6 (6) | — | `PERFIL_FERMENTACION`, `VERSION_PERFIL` |
| Confirmar desactivación | Archiva el perfil para futuros lotes. | `DELETE perfiles/{id}` | Verificada | 36,6 (5) | — | `PERFIL_FERMENTACION`, `VERSION_PERFIL` |

## Usuarios

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Crear bodega → Guardar bodega | Registra la sede y las asignaciones administrativas iniciales. | `POST bodegas` | Verificada | 38,7 (2) | 61,4 | `BODEGA`, `USUARIO_BODEGA` |
| Editar bodega → Guardar bodega | Actualiza la identificación y ubicación de la sede. | `PUT bodegas/{id}` | Verificada | 39,8 (1) | 50,3 | `BODEGA` |
| Crear cuenta | Crea identidad, hash de contraseña y pertenencia inicial. | `POST usuarios` | Verificada | 99,7 (5) | — | `USUARIO`, `USUARIO_BODEGA` |
| Confirmar asignación | Concede acceso a una persona existente en una bodega. | `PUT usuarios/{id}/bodegas/{id}` | Verificada | 61,6 (2) | 47,8 | `USUARIO_BODEGA` |
| Confirmar retiro | Retira la pertenencia a esa bodega. | `DELETE usuarios/{id}/bodegas/{id}` | Verificada | 73,9 (2) | 66,6 | `USUARIO_BODEGA` |
| Guardar rol | Cambia el rol de la persona para la sede seleccionada. | `PATCH usuarios/{id}/rol` | Verificada | 63,6 (3) | — | `USUARIO`, `USUARIO_BODEGA` |
| Guardar contraseña | Reemplaza el hash de acceso. | `PATCH usuarios/{id}/password` | Verificada | 104,3 (1) | 117,7 | `USUARIO` |
| Suspender cuenta / Reactivar cuenta | Cambia el acceso global de la persona. Se ensayaron ambos sentidos. | `PATCH usuarios/{id}/estado` | Verificada | 42,1 (7) | — | `USUARIO` |

## Configuración

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Guardar ficha de la viña | Actualiza identidad, contacto o datos de bodega. El logotipo se guarda al confirmar. | `PUT empresa` | Verificada | 46,7 (3) | — | `BODEGA`, `EMPRESA_CLIENTE` |
| Guardar datos fiscales | Cambia la razón social o el giro. | `PUT empresa` | Verificada | 29,0 (3) | — | `EMPRESA_CLIENTE` |
| Guardar preferencias de aviso | Persiste la selección de canales de aviso. | `PUT empresa` | Verificada | 27,4 (3) | — | `EMPRESA_CLIENTE` |
| Confirmar ampliación | Incrementa la cuota de cubas de la empresa. | `POST empresa/ampliacion` | Verificada | 24,6 (4) | — | `EMPRESA_CLIENTE` |

## Plataforma · Empresas cliente

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Registrar empresa → Confirmar | Crea la empresa, su primera sede y la cuenta administradora. | `POST plataforma/clientes` | Verificada | 86,3 (2) | 104,0 | `BODEGA`, `EMPRESA_CLIENTE`, `USUARIO`, `USUARIO_BODEGA` |
| Suspender / Reactivar → Confirmar | Actualiza el acceso de la empresa cliente. | `PATCH plataforma/clientes/{id}/estado` | Verificada | 17,1 (2) | 44,6 | `EMPRESA_CLIENTE` |

## Plataforma · Catálogos

| Acción | Función | Ruta y método | Resultado API | API ms (n) | Firefox ms | Tablas con escritura observada |
|---|---|---|---|---:|---:|---|
| Guardar entrada · crea cepa | Crea una entrada del catálogo de cepas. | `POST plataforma/catalogos/cepas` | Verificada | 11,5 (1) | — | `CEPA` |
| Guardar entrada · actualiza cepa | Actualiza una entrada del catálogo de cepas. | `PUT plataforma/catalogos/cepas/{id}` | Verificada | 13,7 (1) | — | `CEPA` |
| Guardar entrada · crea material de cuba | Crea una entrada del catálogo de materiales. | `POST plataforma/catalogos/materiales` | Verificada | 12,0 (1) | 32,4 | `TIPO_MATERIAL_CUBA` |
| Guardar entrada · actualiza material de cuba | Actualiza una entrada del catálogo de materiales. | `PUT plataforma/catalogos/materiales/{id}` | Verificada | 13,8 (1) | — | `TIPO_MATERIAL_CUBA` |
| Guardar entrada · crea modelo de dispositivo | Crea una entrada del catálogo de modelos. | `POST plataforma/catalogos/modelos` | Verificada | 12,6 (2) | — | `MODELO_DISPOSITIVO` |
| Guardar entrada · actualiza modelo de dispositivo | Actualiza una entrada del catálogo de modelos. | `PUT plataforma/catalogos/modelos/{id}` | Verificada | 13,1 (1) | — | `MODELO_DISPOSITIVO` |
| Guardar entrada · crea rol | Crea una entrada del catálogo de roles. El alta requiere un código autorizado ausente. | `POST plataforma/catalogos/roles` | Verificada | 15,5 (1) | — | `ROL` |
| Guardar entrada · actualiza rol | Actualiza una entrada del catálogo de roles. | `PUT plataforma/catalogos/roles/{id}` | Verificada | 12,2 (1) | — | `ROL` |

## Alcance y excepciones

- **Inicio de sesión y recuperación.** Iniciar sesión valida credenciales y devuelve un token. La vista de recuperación dirige al administrador y ofrece volver al login. El cambio persistente de contraseña se cuenta en Usuarios. Cerrar sesión elimina la sesión del navegador.
- **Historial de fermentaciones, filtros y exportaciones.** Consultan datos o descargan archivos. Abrir fichas, cambiar de bodega para consultar, cancelar un modal y exportar CSV no generan una escritura de negocio.
- **Dispositivos.** Los botones de edición y asignación corresponden a equipos gestionables. La instalación fija de ESP32 impide desvincularlos desde el inventario. El antiguo alta manual permanece en la API y ya no tiene botón en la pantalla.
- **Alertas.** /alertas redirige a Auditoría. Una atención, resolución o medición con el mismo identificador puede ser idempotente. Los reintentos sin SQL de escritura quedaron fuera de los tiempos.
- **Tablas.** Se muestran las tablas tocadas por el SQL de aplicación en los casos ensayados. Pueden variar por estado o campos. Por ejemplo, guardar únicamente el nombre comercial afecta a EMPRESA_CLIENTE; cambiar también la sede puede afectar a BODEGA. Los disparadores internos quedan fuera del capturador, incluido el registro inicial en RELOJ_PROCESO cuando corresponde una lectura.
- **Automatismos y código sin control visible.** El simulador escribe telemetría de forma asíncrona en LECTURA_TELEMETRIA y MENSAJE_TELEMETRIA, actualiza DISPOSITIVO y puede generar estados y alertas. Su cadencia de cinco minutos no es latencia del botón de inicio. El panel de ajustes de perfil y la regla cinética disponibles en código no se encontraron montados como acciones en las rutas actuales.

## Evidencia

La serie de PostgreSQL incluyó 127 pruebas iniciales, 4 complementarias y 11 de variantes, todas aprobadas. La suite separada sobre SQLite terminó con 397 aprobadas y 18 omitidas. Las pruebas cubrieron además rechazos por rol, datos inválidos, duplicados y escrituras parciales. Estos resultados describen las rutas y los casos ejecutados; la columna Firefox permite distinguir la cobertura real de interfaz.

Fuentes del proyecto: [rutas de pantalla](frontend/src/router/index.js), [servicios web](frontend/src/services), [controles y formularios](frontend/src/views), [componentes compartidos](frontend/src/components), [rutas de la API](backend/app/routers), [modelos de persistencia](backend/app/models.py) y [pruebas funcionales](backend/tests).
