# Cierre del MVP de MOSTO

La presentación cubre cinco lotes simulados. La sexta cuba, REAL-06, queda reservada para la última etapa con el equipo físico. La revisión de partida es `aea3d71` de Fase 3. El software de la presentación se ensayó en `d5bebd8`. Los ensayos anteriores de ML y PostgreSQL sirven de antecedente. El resultado de cada ensayo nuevo se registra por separado.

El seguimiento de las historias de Fase 2 y las secciones pendientes está en la [auditoría funcional](AUDITORIA_MVP_PLATAFORMA.md).

| Orden | Rama | Criterio de aceptación |
|---|---|---|
| Revisión | `codex/mvp-auditoria` | Contrastar los hallazgos con la revisión de partida, identificar dependencias y conservar el plan en Git. |
| 1 | `codex/mvp-monitor` | Una lectura caducada deja de contar en el promedio y en el porcentaje térmico. Se conserva la hora. La ficha utiliza el proceso, la fecha prevista y los datos registrados. |
| 2 | `codex/mvp-operacion` | Recuperación asistida verificable, preferencias de envío rotuladas, retorno al detalle tras autenticación y exportación con alcance explícito. |
| 3 | `codex/mvp-guion` | Recorrido reproducible de cinco minutos por lote normal, desviación, riesgo, actuación e historial. Identificar datos simulados y explicar las limitaciones del modelo. |
| 4 | `codex/mvp-entrega` | Ensayo desde archivos versionados en un entorno independiente, con navegador y permisos reducidos. Registrar el resultado de cortes y restauración. La aceptación presencial se registra por separado. |
| 5 | `codex/mvp-sensores` | Última etapa. Comparar la lectura física con la web y comprobar pérdida y recuperación de señal en REAL-06. Requiere el equipo definitivo. |

## Alcance de la defensa

Las estimaciones de riesgo son experimentales. La validación independiente para uso en bodega, la mensajería externa y la ampliación comercial de cuotas quedan fuera del criterio de aceptación académico. La operación durante la defensa requiere una trayectoria vigente y credenciales válidas. El cierre del lote anterior y la renovación del emisor forman parte de la preparación cuando se alcanza alguno de esos límites.

La suite de backend, el navegador y la prueba en sala responden preguntas distintas. Registrar versión, entorno, rol y resultado permite saber qué recorrido se puede repetir.

## Operación comprobable

- El monitor calcula la vigencia sobre la última observación proyectada al reloj real y el mismo límite de 15 minutos del watchdog. Conserva la fecha al caducar, incluso con la API desconectada.
- Para recuperar el acceso, un administrador de todas las bodegas de la empresa verifica la identidad por el canal habitual y abre **Usuarios y roles → cuenta → Restablecer contraseña**. Comparte la nueva clave por un canal privado. El cambio afecta al siguiente inicio de sesión. Los tokens emitidos anteriormente conservan su vencimiento.
- En **Auditoría**, **CSV selección** descarga las filas cargadas que cumplen los filtros. **CSV histórico completo** consulta todas las incidencias que puede leer el usuario. Un fallo de descarga se informa en pantalla.

## Guion de cinco minutos

Desde `frontend`, ejecutar `npm ci` y `npm run build`. Con las dependencias de `backend/requirements-test.txt` instaladas en el entorno Python, ejecutar desde `backend`:

```powershell
python -m scripts.ensayar_presentacion
```

El comando pide una contraseña local, inicia una API en loopback, crea una base SQLite temporal y entrega 25 horas de historia sintética a través de HTTP v2. Esperar **Ensayo preparado** y abrir la URL indicada (puerto predeterminado 8186). Usar la contraseña elegida con `operador@example.invalid`, `lector@example.invalid` o la cuenta administrativa `demo@example.invalid`. Ctrl+C descarta la sesión efímera. Para presentar la demo otra vez, repetir el arranque. Este respaldo funciona sin internet una vez instaladas las dependencias, compilada la web y disponibles los modelos. La instalación Supabase tiene su propia base, cuentas, claves y volumen. El Compose local anterior usa telemetría legacy.

| Tiempo | Acción en pantalla | Qué puede afirmarse |
|---|---|---|
| 0:00–1:00 | Entrar como operador. Abrir SIM-01 y localizar la última lectura, su hora y el perfil. Volver al monitor. | Las cinco cubas reciben telemetría v2 simulada. REAL-06 aparece disponible para la prueba posterior. |
| 1:00–2:00 | Abrir SIM-03. Leer temperatura y límites, y seguir la evolución de °Brix en el gráfico. | La reproducción sintética aplica enfriamiento con una semilla fija. La desviación térmica compara la medición con el perfil. |
| 2:00–3:00 | Comparar el riesgo de SIM-03 con SIM-01. Indicar origen, hora y cobertura del cálculo. | En el arranque verificado se obtuvieron 52,4 % y 0,0 %, respectivamente. El porcentaje evoluciona con nuevas muestras. Se trata de riesgo experimental en ventanas sintéticas. |
| 3:00–4:00 | Abrir la incidencia térmica de SIM-03 en Auditoría, atenderla y registrar una nota. Mostrar condición observada y gestión humana. | Se conserva quién actuó y cuándo. Una temperatura posterior por sí sola no demuestra el efecto de la intervención. |
| 4:00–5:00 | Entrar en otra sesión como lector, consultar la misma ficha y descargar el CSV. Cerrar mostrando la reserva física. | La gestión es visible en otra sesión. El CSV histórico incluye las incidencias accesibles. La prueba instrumental se acredita aparte. |

**Evidencia del modelo.** El test limpio original anticipó 4 de 9 paradas sintéticas, con mediana de 5,5 h entre las detectadas. En frío detectó 1 de 3 y en nutrientes 0 de 3. En la reserva adicional de 20 trayectorias independientes a 240 h, la condición limpia anticipó 6 de 12 eventos, con mediana de 6,5 h, 16 ventanas falsas positivas y cero abstenciones en 1.460 ventanas. Con dos horas de latencia hubo 1.460 abstenciones. [Resultados de la reserva](evidencias/robustez-ml-evaluation.json). Los lotes del guion llegan a 720 h. El guion no acredita rendimiento enológico durante esos 30 días ni en vino real. [Ficha del modelo](FICHA_MODELO_EXPERIMENTAL.md) · [Ensayos con reserva independiente](ROBUSTEZ_PIPELINE_ML.md)

Para comprobar el arranque sin intervención, usar `python -m scripts.ensayar_presentacion --comprobar --puerto 0`. El comando termina con error si falta alguna estimación o la incidencia reproducible de SIM-03.

## Entrega y continuidad

**Ensayo funcional automatizado.** En el entorno de pruebas de Python, instalar `playwright` y ejecutar `python -m playwright install firefox` durante la preparación. Desde `backend`, ejecutar `python -m scripts.ensayar_presentacion --probar-navegador --puerto 0` tras compilar Vue. Si Firefox y Playwright usan otro intérprete, indicar su ejecutable en `MOSTO_PYTHON_NAVEGADOR`. El ensayo crea sus propias cuentas y termina al finalizar las comprobaciones. Con ese entorno Python activado, `npm run test:mvp` desde `frontend` compila y ejecuta el mismo recorrido. Para repetir el guion a mano, arrancar el mismo comando sin las opciones.

**Cuando se suspenda el portátil o falte internet.** En operación con Supabase, consultar `/api/ready`, esperar la recuperación de las entregas y verificar las horas de lectura y los cinco riesgos antes de presentar. Con el emisor detenido la historia permanece en la base. En un navegador abierto el monitor puede conservar la última lectura y la deja de evaluar al superar 15 min. Un acceso nuevo a Supabase requiere conectividad. El ensayo efímero permite continuar el recorrido local si el servicio remoto sigue inaccesible. Anunciar que se abrió una reproducción independiente.

**Trasladar la instalación operativa.** El responsable de despliegue conserva en un directorio privado `.env.operacion`, `backend/artifacts/flota-operacion/fleet.json`, `device-keys.env` y el directorio completo del emisor. Para una copia consistente, detener solo el servicio `simulator` y copiar `/state/.` con `docker compose cp simulator:/state/. <directorio-privado>`; reanudarlo con `docker compose start simulator`. En el host de destino, disponer de la misma revisión, certificado, manifiesto y claves y crear los contenedores con `docker compose create`. Copiar el contenido respaldado al volumen del contenedor detenido con `docker compose cp <directorio-privado>/. simulator:/state/`. Habilitar un solo emisor sobre esa flota. Confirmar `/api/ready`, lecturas nuevas en las cinco cubas y conservación de los procesos anteriores. El respaldo PostgreSQL se ensaya por separado con `python -m scripts.test_postgres --pg-bin "<bin de PostgreSQL>" --restore-drill`.

**Vencimiento de credencial.** El administrador consulta las credenciales de cada dispositivo en `/api/dispositivos/{id}/credenciales`. Antes del vencimiento emite otra con POST al mismo recurso (origen `simulado`, etiqueta y días de vigencia), sustituye solo su valor en el archivo privado y reinicia el emisor. Si el estado ya es `blocked`, ejecutar el emisor con su mismo manifiesto y estado más `--retry-blocked` una vez corregida la clave. Verificar recepción y revocar la anterior por su ID. La rotación conserva la secuencia del mismo lote.

**Límite de 720 h.** El operador confirma el estado `completed`, anota proceso y última lectura y finaliza ese proceso. Abre el siguiente en la misma cuba con su perfil y fecha prevista. El administrador registra una calibración `synthetic_identity` en `/api/dispositivos/{id}/calibraciones` con la receta del nuevo proceso, su `process_id`, la `fecha_inicio` exacta como `process_start` y `valid_from`, semilla y duración. Preparar un manifiesto para el sucesor con el nuevo ID de calibración y `first_sequence=0`. Usar otro archivo `--state` para esa receta. Las demás cubas pueden seguir con el emisor y estado anteriores. El historial y el archivo de estado del lote terminado se conservan. La regresión `test_winery_horizon_key_rotation_and_next_process` reproduce el vencimiento, el fin de trayectoria y la primera recepción del sucesor en una base aislada.

**Pendiente en sala.** Una segunda persona hará el recorrido con la cuenta de lectura y el teléfono en la red prevista. Para el despliegue Docker, configurar `MOSTO_BIND_ADDRESS` con la IP LAN del portátil antes de recrear el frontend y abrir desde el teléfono `http://<IP-del-portátil>:8080`. Comprobar acceso, firewall y aislamiento entre clientes en esa red. Anotar hora, equipos y resultado. La prueba en Firefox con tamaño de móvil cubre la interfaz. REAL-06 conserva su propia aceptación de banco como última etapa.

## Aceptación de REAL-06 · última etapa

1. En la sala, identificar el dispositivo físico, el proceso asignado a REAL-06 y el camino hasta la API. Registrar quién toma la muestra y con qué instrumento.
2. Tomar una lectura de temperatura del vino de caja. Conservar en la misma evidencia la unidad, la hora de observación, el recibo v2 con origen físico y el valor que aparece en la web. Anotar la precisión mostrada por cada instrumento.
3. Desconectar y reconectar. Conservar la última hora antes del corte, comprobar el cambio de frescura y observar que una nueva muestra recupera el seguimiento. Comprobar la calidad de cada canal por separado.
4. Presentar °Brix únicamente con la calibración del flotador identificada y contrastada. La estación física demuestra adquisición de señales. Los resultados de riesgo del guion proceden de los cinco lotes simulados.

## Evidencia de ejecución del 29 de noviembre de 2026

| Entorno | Resultado observado |
|---|---|
| Checkout independiente de Git en Windows | Se instalaron las dependencias de Vue y se compiló el sitio. El ensayo de navegador arrancó con una base propia y las tres cuentas locales. |
| Firefox de escritorio y móvil (390 × 844) | Operador regresó al detalle después de expirar la sesión, atendió la alerta, añadió una nota y una medición manual. Lector consultó ambos registros desde otra sesión. Se comprobó REAL-06 sin datos. Al simular 16 minutos sin conexión, el monitor marcó las cinco lecturas como antiguas. Al reconectar, volvió a mostrar datos de SIM-03. |
| Acceso y descargas | El administrador restableció una contraseña desde Usuarios y roles. El lector ingresó con la nueva contraseña mediante el recorrido de teclado con la página ampliada. Se descargaron CSV de selección y del histórico, se comprobó una selección vacía y se reprodujo un fallo de exportación. Una regresión independiente verifica un histórico con más de 500 incidencias resueltas. |
| Contenedores Linux con imágenes de esta revisión | En una red Docker aislada, Nginx, API, PostgreSQL 16 y emisor v2 entregaron cinco estimaciones. Tras detener el emisor se copió su directorio de estado a un volumen nuevo. El emisor de reemplazo arrancó sobre la misma flota de prueba y la API conservó los cinco riesgos. |
| Restauración PostgreSQL 18.4 | Un respaldo de prueba se restauró en otra base vacía. Se verificaron 31 tablas, 42 filas, 311 restricciones y la revisión Alembic `0010_clock_projection`. |
| Suite de backend en PostgreSQL 18.4 | En la revisión `d5bebd8` pasaron 389 pruebas. Se omitió una prueba exclusiva del respaldo SQLite, ejecutada por separado. |
| Respaldo SQLite | Las cuatro pruebas de respaldo pasaron en SQLite. |
