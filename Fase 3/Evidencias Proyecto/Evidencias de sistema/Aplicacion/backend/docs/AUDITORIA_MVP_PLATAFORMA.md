# Auditoría funcional de la plataforma MOSTO

**Dictamen al 30 de noviembre de 2026.** La demostración de cinco cubas simuladas funciona. El MVP comprometido en Fase 2 sigue abierto. Tras integrar la administración de empresas, 14 de 25 historias imprescindibles tienen su flujo principal operativo. Quedan 11 con implementación o verificación pendiente (44 %). Una base precargada permite mostrar el monitor aunque falten operaciones para poner en marcha una bodega nueva. La aceptación presencial y REAL-06 quedan al final del plan.

## Cómo se revisó

Sobre una base SQLite efímera con la flota v2, Firefox abrió monitor, detalle genérico, detalle SIM-03, proceso 3, redirección de alertas, inventario, perfiles, bitácora, usuarios y empresa. Se repitió con administrador, operador y lector. En las 30 aperturas se registraron encabezados, controles de escritura, excepciones de página y respuestas de API fallidas. El administrador abrió las diez sin errores observados. Operador y lector recibieron 403 al entrar directamente a usuarios y empresa, como exige la API. Las otras ocho rutas cargaron con ambos roles. Abrir una ruta comprueba la carga inicial. La evidencia previa de escrituras, restauración y continuidad está en [Cierre del MVP](CIERRE_MVP.md).

## Hallazgos iniciales por sección (antes de las correcciones)

| Sección y evidencia | Qué se puede presentar | Brecha, impacto y prueba de aceptación |
|---|---|---|
| Acceso y recuperación · LoginView, auth.py, recorrido de Firefox | Inicio de sesión, retorno a la ruta y recuperación por administrador ya probados en el cierre anterior. | El restablecimiento cambia la clave para nuevos accesos. Los tokens emitidos conservan su vigencia. Explicitarlo en operación; revocación de sesiones queda como mejora posterior. |
| Monitor · DashboardView y API de cubas | Cinco lecturas simuladas, filtros, perfil térmico y última observación. El ensayo anterior verificó caducidad a los 15 minutos. | Mantener como regresión el promedio y el porcentaje evaluable cuando una cuba queda sin datos. Abrir el monitor hoy funcionó con los tres roles. |
| Detalle y ciclo de vida · CubaDetailView, processes.py | SIM-03 abre con telemetría, curvas y riesgo. REAL-06 puede permanecer vacía. Inicio y cierre usan permisos por bodega. | Un alta o cierre modifica el lote. Probarlos en ensayo aislado, consultar el proceso cerrado y comprobar que conserva sus medidas. El ensayo de sucesión de 720 h ya cubre el recorrido en API. |
| Historial y comparación · ProcessHistoryView, CurveComparisonPanel | El proceso 3 abre para los tres roles. Hay pruebas de cortes históricos, segmentos, calibraciones y procesos cerrados. | Ambos selectores consultan el listado completo aunque existe /api/procesos/pagina. Mejora de escala. Para una flota con muchos lotes, paginar también las referencias y conservar la selección al cambiar el filtro. |
| Alertas y exportación · AlertsAuditView, EpisodeEvidence | Detección, atención, notas, estado de la señal y CSV diferenciados. El flujo de dos sesiones ya fue ensayado. | La vista cubre las 500 más recientes y las abiertas anteriores. Para la defensa usar CSV histórico al pedir el universo completo. Mantener prueba de fallo de descarga y de más de 500 incidencias. |
| Bitácora · BinnacleView, binnacle.py | Calendario, filtros y autor autenticado. Notas con proceso y alerta enlazan con la ficha. | Firefox mostró al lector «Escribir la primera entrada». También se ofrecen cubas de solo lectura al usuario con roles mixtos. Mostrar escritura y destinos únicamente donde puede operar. El listado completo queda como mejora de escala. |
| Mediciones e intervenciones · ManualMeasurementsPanel e InterventionsPanel | Medición con unidad, método, hora y evidencia. El servidor valida relaciones, anulaciones, acciones y concurrencia. El lector consultó una medición en la prueba anterior. | Conservar como evidencia una acción humana con autor y fecha y distinguirla de la recuperación observada. La apertura del detalle en esta revisión no ejercita todas las transiciones. |
| Inventario IoT · DevicesView, devices.py, master.py | Conexión, lectura, asignación y origen se obtienen de la API. | El lector vio «Registrar dispositivo». El selector ofrece tres modelos fijos y la API rechaza modelos fuera de catálogo. El código visual asigna el prefijo ESP32 incluso a nodos simulados. Usar catálogo real, identidad neutral y destinos autorizados. Verificar alta y asignación sin tocar la flota operativa. |
| Perfiles y umbrales · ThresholdsView, profile_versions y profile_overrides | Perfil vigente, historial y ajustes del proceso tienen persistencia. Los lotes iniciados conservan el perfil aplicado. | Operador y lector vieron «Nuevo perfil» y «Editar umbrales». La política reserva los cambios al enólogo o administrador de esa bodega. Probar edición con roles mixtos y consulta con lector. |
| Usuarios · UsersView, users.py | El administrador puede crear cuentas, cambiar rol, suspender y restablecer contraseña. El servidor protege al último administrador. | Por URL directa un lector abre el encabezado y controles administrativos antes del 403. Dar un estado explícito de acceso restringido tanto en usuarios como en empresa. |
| Empresa · CompanyConfigView, company.py | El administrador edita identidad y preferencias. Las preferencias de SMS y correo se guardan. | Con campos ausentes el servidor completa RUT, razón social, dirección, valle, correo y teléfono con datos concretos de otra viña. Mostrar ausencias y permitir guardar o borrar sin que reaparezcan. La ampliación de cuota es un ajuste local de capacidad. El envío de mensajes y la facturación quedan fuera del guion. |
| Simulación e inferencia · winery.py, ml_service.py | Cinco recetas reproducibles, recepción v2, modelo experimental y restauración del emisor demostrados. | El test limpio previo anticipó 4/9 eventos. Las trayectorias de demostración no validan predicción en vino real. Presentar el riesgo junto a origen y hora; una incidencia térmica procede de la regla de perfil. |
| Despliegue, persistencia y sala · Compose, watchdog, pruebas PostgreSQL | La revisión anterior reconstruyó imágenes, restauró PostgreSQL y recuperó la flota desde otro volumen. Hay ensayo local v2 sin internet una vez preparado. | Falta acreditar la red del recinto con el teléfono y una segunda persona. Registrar URL alcanzable, hora, rol, pérdida y recuperación. |
| REAL-06 · firmware, telemetría v2 | Existe contrato para procedencia, calibración, credencial y calidad por canal. | Último hito. Registrar el mismo valor de temperatura en instrumento, recibo y web. Desconectar y reconectar. Presentar °Brix solo con calibración contrastada. |

## Alcance académico y criterios de aceptación

Se contrastaron las diez épicas con rutas de API, esquemas, pantallas y ensayos disponibles. Las historias definen 25 Must, 10 Should y 5 Could, además del spike HU-27B. Las prioridades que siguen son las del documento de historias. Fuentes de Fase 2: [Historias de Usuario](<../../../../../../Fase 2/Evidencias Proyecto/Evidencias Documentación/Historias de Usuario.docx>), [Backlog Priorizado](<../../../../../../Fase 2/Evidencias Proyecto/Evidencias Documentación/Backlog Priorizado.docx>), [Definition of Done](<../../../../../../Fase 2/Evidencias Proyecto/Evidencias Documentación/Definition of Done.docx>), [Plan de Pruebas y Evidencias](<../../../../../../Fase 2/Evidencias Proyecto/Evidencias Documentación/Plan de Pruebas y Evidencias.docx>).

«Operativa» indica que existe el flujo principal. «Parcial» identifica un criterio pendiente o una diferencia con el diseño académico. «Pendiente» indica que falta el flujo de usuario. Las pruebas en navegador cubren el recorrido indicado arriba y las reseñadas en los resultados. Una revisión de código por sí sola no certifica la aceptación en sala.

| Historia | Prioridad | Estado | Evidencia y criterio para cerrar | Caso de Fase 2 |
|---|---|---|---|---|
| HU-01 · Iniciar sesión | Must | Operativa | Acceso. Login y ámbito por empresa activa. Probar acceso válido, credenciales erróneas y suspensión con la misma cuenta. | CP-01 |
| HU-02 · Registrar una empresa cliente | Must | Operativa | Empresas. La cuenta de plataforma registra una empresa activa con su primera bodega y administrador. La suspensión bloquea nuevos accesos y nuevas peticiones con credenciales ya emitidas. Reactivar conserva las asignaciones. | CP-02 |
| HU-03 · Asignar un rol por bodega a una persona | Must | Operativa | En Usuarios y roles, un administrador asigna una persona existente a otra bodega, edita su rol y retira únicamente esa asignación. La fecha se registra al crear la membresía. El resto de sus accesos se conserva. | CP-03 |
| HU-04 · Gestionar mi perfil de usuario | Should | Pendiente | Usuarios. Falta la edición del nombre y teléfono por el titular con empresa y rol protegidos. | CP-28 |
| HU-05 · Activar y desactivar personal de mi empresa | Should | Operativa | Usuarios. Suspensión y reactivación por administrador. Comprobar la conservación del autor en una intervención anterior. | CP-27 |
| HU-06 · Gestionar bodegas | Must | Operativa | Desde Configuración de la viña se abre Administrar bodegas y roles. El directorio permite crear una sede y editar la seleccionada con nombre, dirección, valle, comuna y región. Se valida el nombre único por empresa y se conservan sus administradores. | CP-02 |
| HU-07 · Registrar cubas | Must | Operativa | El operador registra una cuba desde el monitor. La API conserva los siete campos y rechaza duplicados en la bodega, materiales inexistentes, capacidad inválida y destinos sin permiso. | CP-06 |
| HU-08 · Cambiar el estado operativo de una cuba | Must | Operativa | El operador cambia el estado de la cuba. Un lote abierto impide enviarla a mantención o fuera de servicio. Los tres cierres la liberan. | CP-06 |
| HU-09 · Listar y filtrar cubas | Should | Parcial | Monitor. Filtros térmicos y de cepa. Faltan filtros de sector y estado operativo por bodega, y verificar material y equipos en el listado. | CP-07 |
| HU-10 · Registrar un dispositivo | Must | Parcial | Dispositivos. Registro por MAC y modelo del catálogo. El alta fija el estado activo y deja firmware vacío. Incorporar ambos campos al alta. | CP-08 |
| HU-11 · Asignar un dispositivo a una cuba | Must | Parcial | Dispositivos. Se valida la empresa. Vincular cierra automáticamente la asignación anterior. El requisito pide rechazar una segunda y un equipo inactivo o en mantención. | CP-09 |
| HU-12 · Desasignar un dispositivo conservando el historial | Must | Operativa | Dispositivos. Desvincular fecha el fin y conserva la fila histórica. Verificar en una reasignación que las lecturas anteriores siguen con el lote original. | CP-09 |
| HU-13 · Cambiar el estado de un dispositivo | Should | Pendiente | Dispositivos. Falta editar estado y firmware. Al confirmar una baja con asignación vigente debe cerrarse su intervalo en la misma transacción. | CP-28 |
| HU-14 · Ver la salud de un dispositivo | Should | Parcial | Dispositivos. Hay conexión, batería y señal según disponibilidad. Verificar voltaje, hora y destaque de batería baja con un reporte controlado. | CP-18 |
| HU-15 · Gestionar perfiles de fermentación por variedad | Must | Operativa | Perfiles. Creación, edición, archivo y validación por bodega. Repetir nombre en la misma cepa y ensayar límites de pH y selección tras archivar. | CP-10 |
| HU-16 · Consultar los catálogos de referencia | Must | Parcial | Catálogos. Cepas, materiales y modelos tienen GET. Usuarios define las opciones de rol en el cliente. Falta acreditar unicidad de cada catálogo y mantenimiento por plataforma. | CP-05 |
| HU-17 · Definir umbrales específicos de una fermentación | Should | Operativa | Perfiles. Ajustes autorizados, auditados y heredados por lote. Comprobar que cambiar solo un máximo conserva los demás valores. | CP-22 |
| HU-18 · Consultar los umbrales vigentes de una fermentación | Must | Parcial | Perfiles. Se muestran valores efectivos. En Fase 3 se congela el perfil al iniciar. Fase 2 pide efecto inmediato al editar el perfil base. Acordar y documentar cuál criterio se acepta. | CP-14 |
| HU-19 · Iniciar una fermentación | Must | Operativa | El operador elige un perfil activo de la bodega. El servicio valida capacidad y duración de 3 a 45 días y conserva el objetivo de 0 °Brix. El lote iniciado ocupa la cuba. | CP-12 |
| HU-20 · Finalizar, detener o cancelar una fermentación | Must | Operativa | El cierre guarda resultado, fecha y datos de cierre ingresados. Una detención nueva o cancelación libera la cuba. Los lotes detenidos antiguos sin fecha conservan la reserva hasta que el operador registra su cierre. | CP-13 |
| HU-21 · Consultar fermentaciones en curso e historial | Must | Parcial | Historial. Se listan lotes y detalles. Probar filtros combinados de estado, cuba, variedad y fechas con dos bodegas. Los selectores todavía cargan el listado completo. | CP-14 |
| HU-22 · Ver detalle y progreso de una fermentación | Should | Parcial | Detalle. Hay curva, últimos valores y cinética. Contrastar objetivo, avance, caída diaria y días restantes contra un lote con referencias conocidas. | CP-24 |
| HU-23 · Recibir las lecturas de los dispositivos | Must | Operativa | Telemetría. Contrato v2 y emisor simulado con asignación, marcas de tiempo y control de reenvíos. Comparar aceptación de los dos tipos de nodo en la etapa física. | CP-16, CP-17 |
| HU-24 · Recibir el estado de los dispositivos | Should | Parcial | Telemetría. Existe reporte de estado de nodo. Probar batería 0–100, RSSI no positivo y reenvío de igual fecha con el protocolo de la presentación. | CP-18 |
| HU-25 · Monitorear una cuba en tiempo real | Must | Parcial | Monitor. Refresco y caducidad ensayados. Probar las cuatro magnitudes, límites y exclusión de canales inválidos con paquetes parciales y sin inventar valores ausentes. | CP-19 |
| HU-26 · Invalidar una lectura errónea | Could | Pendiente | Calidad. Hay calidad por canal al ingresar y anulación de medición manual. Falta marcar y revertir una lectura telemétrica ya recibida y definir su efecto sobre incidencias históricas. | CP-30 |
| HU-27 · Generar alertas automáticas por desviaciones | Must | Parcial | Alertas. En v2 hay episodios térmicos y regla cinética optativa. El motor antiguo contempla pH. Falta demostrar por v2 pH y caída diaria con umbral efectivo, calidad, deduplicación y recuperación. | CP-21, CP-22 |
| HU-27B · Predecir el riesgo de parada de fermentación (spike de I+D) | Could | Experimental | Inferencia. Hay modelo y ensayo con datos simulados. Mantener visible su carácter experimental y separar el resultado estimado de la evidencia del sensor. | CP-25 |
| HU-28 · Ver las alertas pendientes | Must | Parcial | Alertas. Listado, severidad, estado e incidencias abiertas. Verificar filtro de bodega e indicador de pendientes con dos bodegas y distintos permisos. | CP-23 |
| HU-29 · Atender y resolver una alerta | Must | Operativa | Alertas. Atención y resolución auditadas con autor y nota. El recorrido de dos sesiones conserva la actuación y permite consultarla como lector. | CP-23 |
| HU-30 · Recibir notificaciones de alertas críticas | Could | Pendiente | Notificaciones. Se guardan preferencias. Falta entrega de correo o mensaje crítico a destinatarios activos de la bodega y constancia del envío. | CP-31 |
| HU-31 · Registrar una intervención | Must | Parcial | Bitácora. Registro firmado por sesión y vínculo con proceso. La dosis es opcional en el esquema. Validar tipo, descripción y dosis para las cinco intervenciones exigidas. | CP-15 |
| HU-32 · Consultar la bitácora de una fermentación | Must | Parcial | Bitácora. Existe consulta por proceso y calendario. Contrastar filtro combinado de tipo y fechas, dosis y autor, con acciones de dos usuarios. | CP-15 |
| HU-33 · Ver las intervenciones sobre el gráfico de lecturas | Could | Pendiente | Gráficos. Hay referencias a intervenciones en evidencia. Falta acreditar marcadores seleccionables por hora con dosis y autor sobre las curvas exigidas. | CP-32 |
| HU-34 · Consultar el historial gráfico de una fermentación | Should | Parcial | Historial. Hay curvas históricas y comparación. Falta acreditar selección de las cinco señales, zoom, límites y consulta de un año en menos de 2 s. | CP-29 |
| HU-35 · Obtener el resumen de una fermentación cerrada | Should | Parcial | Reportes. Se consulta el proceso cerrado. Falta acreditar resumen de duración, °Brix, extremos de pH y temperatura, alertas por severidad, intervenciones y exportación PDF. | CP-29 |
| HU-36 · Exportar lecturas a CSV | Could | Pendiente | Reportes. El CSV actual exporta incidencias y la comparación exporta evidencia JSON. Falta CSV de lecturas por proceso, fechas y validez con ámbito de empresa. | CP-32 |
| HU-37 · Separar la información entre empresas y aplicar permisos por rol | Must | Operativa | Permisos. Pruebas con dos empresas y roles mixtos. Las pantallas filtran acciones y destinos. Repetir pruebas de ámbito al incorporar cada nueva escritura. | CP-04 |
| HU-38 · Rechazar datos inconsistentes | Must | Parcial | Se probaron límites de duración, pertenencia, unicidad y cierres concurrentes. Queda contrastar los rangos de pH, °Brix, batería y señal en los contratos de telemetría contra CP-05 y CP-17. | CP-05, CP-17 |
| HU-39 · Autenticar a los dispositivos al enviar datos | Must | Operativa en v2 | Credenciales IoT. Hay credenciales individuales y revocables. Ensayar rechazo tras rotación y comprobar configuración de los endpoints de demostración en el entorno de entrega. | CP-26 |
| HU-40 · Soportar el crecimiento de las lecturas | Could | Sin acreditar | Rendimiento. Hay paginación y pruebas de consultas. Falta ensayo de 10 nodos por minuto durante un año equivalente (5,2 millones de lecturas), panel bajo 2 s y política de archivo. | CP-33 |

## Plan por rama y orden de presentación

| Orden | Rama integrada o propuesta | Entregable verificable |
|---|---|---|
| 0–3 · integrado | codex/revision-auditoria, codex/revision-empresa, codex/revision-permisos, codex/revision-inventario | Diagnóstico inicial, empresa sin datos inventados, controles por rol y catálogo real de dispositivos. Merges 248b4a8, da5e02b, 60c8f5c y 692ef8b. |
| 4 · integrado | codex/revision-trazabilidad | Relacionar cada historia con una pantalla, comportamiento o brecha comprobable. |
| 5 · integrado | codex/revision-alta-cubas | HU-07. Registrar una cuba desde una sesión de operador, recargarla y rechazar duplicado, capacidad inválida y bodega de solo lectura. |
| 6 · integrado | codex/revision-ciclo-cuba | HU-08, 19, 20 y parte de 38. Iniciar con datos válidos, finalizar, detener o cancelar lotes distintos, conservar datos y reutilizar la cuba. Probar concurrencia y migración. |
| 7 · integrado | codex/revision-bodegas-roles | HU-03 y 06. Crear dos bodegas, asignar y retirar un rol por bodega. Comprobar el acceso con sesiones distintas. |
| 8 · integrado | codex/revision-clientes | HU-02. Alta y ciclo de empresa por administrador de plataforma, con pruebas de aislamiento y reactivación. |
| 9 | codex/revision-dispositivos | HU-10, 11, 12, 13 y 16. Firmware, estado, catálogos y asignación histórica. Bloquear una segunda asignación implícita. |
| 10 | codex/revision-alertas-umbrales | HU-15, 18, 23, 25 y 27–29. Acordar vigencia del perfil y probar canales y alertas en v2 con señales sintéticas controladas. |
| 11 | codex/revision-bitacora-historial | HU-21, 31 y 32. Filtros combinados y dosis de las intervenciones. Verificar trazabilidad en proceso cerrado. |
| 12 | codex/revision-aceptacion | Completar los criterios Must restantes de la matriz con navegador y PostgreSQL. Registrar entorno, fecha, resultados y cualquier cambio aceptado de alcance. Priorizar después los Should y Could abiertos por valor para la defensa. |
| 13 | codex/revision-sala | Repetir el guion en la red del recinto con teléfono y una segunda persona. Registrar acceso, pérdida de conexión y recuperación. |
| 14 · último | codex/mvp-sensores | REAL-06. Contrastar instrumento, recibo y web, desconectar y reconectar. Acreditar cada canal con su calibración y hora. |

Cada sección de implementación se integra en develop después de verificar su criterio. El cierre técnico anterior documenta el guion simulado. El cierre académico requiere evidencia por historia Must o un cambio de alcance aceptado.


## Evidencia de la implementación de HU-07

En una base efímera, Firefox inició sesión como operador, registró ENSAYO-07 de 2100,25 L con material del catálogo, recargó el monitor y encontró su ficha en estado «En uso». El lector carecía del botón de alta. Una cuba registrada en uso solo cuenta como fermentación cuando tiene un proceso activo. El ensayo siguió con la consulta móvil, la desconexión y el acceso administrativo.

La suite de backend en SQLite terminó con 377 pruebas aprobadas y 17 omitidas. En un clúster PostgreSQL 18.4 aislado pasaron las tres pruebas específicas de alta, incluidos el permiso mixto por bodega, el rechazo para lector y enólogo y el uso del mismo código en dos bodegas distintas. La compilación de producción de Vue y el recorrido de Firefox finalizaron correctamente.

Para reproducir desde la aplicación, ejecutar en frontend `npm run build`; desde backend, `python -m pytest -q` y `python -m scripts.ensayar_presentacion --probar-navegador --puerto 0`. El ensayo requiere Firefox de Playwright y permite indicar su intérprete con MOSTO_PYTHON_NAVEGADOR. Las pruebas del alta están en [test_access.py](../tests/test_access.py) y [recorrido_mvp.py](../../frontend/tests/recorrido_mvp.py).


## Evidencia del ciclo de fermentación

El recorrido en Firefox abrió la ficha de ENSAYO-07 como operador, cambió su estado a disponible, eligió un perfil de fermentación, inició un lote y registró una detención con observaciones. La ficha volvió a mostrar la cuba disponible.

Las pruebas de API ejercitaron cada uno de los tres resultados de cierre. Después de iniciar un lote nuevo en la misma cuba, verificaron que las lecturas, alertas y notas previas conservaban el identificador del proceso original. En PostgreSQL, dos solicitudes simultáneas de cierre produjeron un único resultado. La migración 0011 conserva la reserva de los procesos detenidos antiguos que carecen de fecha de término.

La suite completa en PostgreSQL 18.4 terminó con 397 pruebas aprobadas y 1 omitida. En SQLite pasaron 380 y se omitieron 18. La compilación de producción y el recorrido en Firefox terminaron correctamente.

**Corte anterior, tras el ciclo de fermentación.** De las 25 historias Must, 11 tienen su flujo principal operativo, 12 son parciales y 2 están pendientes. El 56 % requiere implementación o verificación adicional. El indicador pondera cada historia por igual. La siguiente sección corresponde a las bodegas y sus roles (HU-03 y HU-06).


## Bodegas y roles (HU-03 y HU-06)

Desde Usuarios y roles, el administrador elige la bodega para editar su ficha o gestionar su equipo. Puede asignar una cuenta existente a la sede y cambiar o retirar su rol allí. El retiro conserva la cuenta y las demás asignaciones. Al crear una sede se mantiene el acceso de los administradores activos que ya administraban todas las bodegas de esa empresa. Se conserva al menos una cuenta capaz de administrar la empresa completa.

**Corte anterior, tras bodegas y roles.** De las 25 historias imprescindibles, 13 tienen su flujo principal operativo. Otras 11 están parciales y una sigue pendiente, el alta y ciclo de vida de empresas cliente (HU-02). Queda un 48 % de historias con trabajo de implementación o verificación. Los sensores físicos siguen en el último hito.

Firefox creó una segunda bodega, editó la comuna, asignó una persona existente como enóloga y retiró esa asignación. Luego abrió la cuenta en la bodega original. La API verificó aislamiento entre empresas, nombres duplicados, permisos bajo la misma sesión tras retirar una asignación y protección del último administrador global. Pasaron 45 pruebas de acceso y migraciones en PostgreSQL. En SQLite la suite ejecutada pasó 381 pruebas con 18 omitidas. Una prueba adicional, ejecutada por separado, confirmó que crear la sede conserva el acceso de dos administradores globales. La compilación de producción de Vue finalizó correctamente.


## Administración de empresas cliente (HU-02)

El administrador de plataforma inicia sesión en el acceso habitual y abre Empresas cliente. El alta registra en una sola transacción el nombre, el correo y la dirección de la empresa, su primera bodega y la cuenta de quien la administrará. Un nombre de empresa duplicado o una cuenta inicial ya registrada rechazan el alta completa. La cuenta de plataforma carece de permisos para consultar las cubas de las empresas.

La suspensión conserva bodegas, usuarios e historial y deniega las siguientes peticiones del personal, incluso con un token vigente. En el navegador, la siguiente consulta redirige al inicio de sesión. Tras la reactivación, el personal activo recupera los permisos anteriores. Los tokens que aún estén vigentes pueden volver a autorizar solicitudes al reactivar la empresa.

**Para el ensayo presencial.** Antes de iniciar el ensayo local, define la variable de entorno privada `MOSTO_ENSAYO_CLAVE_PLATAFORMA` con una clave propia de al menos 12 caracteres. El ensayo crea la cuenta `plataforma@example.invalid` en su base efímera. El recorrido automatizado genera una clave temporal independiente.

**Para la instalación.** Desde el directorio backend y con la base de destino configurada, el responsable de despliegue puede ejecutar `python -m scripts.crear_admin_plataforma --nombre "Administración" --correo correo@dominio.cl` con su correo real. El comando solicita la contraseña sin mostrarla. Rechaza correos en uso y conserva los privilegios de las cuentas existentes.

**Avance funcional actualizado.** De las 25 historias imprescindibles, 14 tienen su flujo principal operativo y 11 siguen parciales. El siguiente bloque cubre firmware, estado y asignaciones de dispositivos. El equipo físico se conecta en el último hito.

**Verificación del 30 de noviembre.** En Firefox se registró una empresa con su primer administrador, se suspendió desde una segunda sesión y se comprobó el bloqueo del acceso ya abierto y del nuevo inicio de sesión. Al reactivarla, el administrador recuperó su bodega. En SQLite pasaron 385 pruebas y se omitieron 18. En PostgreSQL pasaron las 30 pruebas seleccionadas de acceso y empresas.
