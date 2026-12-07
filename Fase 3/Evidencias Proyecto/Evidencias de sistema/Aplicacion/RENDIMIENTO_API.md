# Rendimiento de la API de MOSTO

Comparación del backend anterior en Docker con la revisión optimizada, usando los mismos casos, datos de prueba y PostgreSQL 16 local. Se midió el tiempo desde la petición FastAPI hasta la respuesta en TestClient. Se incluyen respuestas HTTP satisfactorias, incluidas operaciones idempotentes. Los tiempos no incluyen navegador ni red hacia Supabase. El contador SQL incluye las sentencias enviadas por SQLAlchemy; los disparadores pueden ejecutar trabajo adicional.

## Lecturas

39 rutas. Mediana conjunta de las peticiones: 15,0 → 13,6 ms.

| Método y ruta | Muestras antes / después | Antes (ms) | Después (ms) | Cambio | SQL antes / después |
|---|---:|---:|---:|---:|---:|
| `GET /api/alertas` | 12 / 12 | 22,9 | 18,0 | -21,4 % | 2,0 / 2,0 |
| `GET /api/alertas/exportar` | 3 / 3 | 29,6 | 23,3 | -21,2 % | 2,0 / 2,0 |
| `GET /api/alertas/metricas` | 6 / 6 | 17,2 | 13,1 | -23,9 % | 2,0 / 2,0 |
| `GET /api/alertas/{id}` | 4 / 4 | 13,8 | 13,6 | -1,7 % | 2,0 / 2,0 |
| `GET /api/alertas/{id}/eventos` | 2 / 2 | 19,9 | 17,1 | -14,1 % | 3,0 / 3,0 |
| `GET /api/auth/me` | 6 / 6 | 6,8 | 8,3 | 22,3 % | 2,0 / 2,0 |
| `GET /api/bitacora` | 13 / 13 | 13,4 | 11,5 | -14,4 % | 2,0 / 2,0 |
| `GET /api/bodegas` | 11 / 11 | 11,8 | 10,5 | -11,3 % | 2,0 / 2,0 |
| `GET /api/bodegas/{id}` | 2 / 2 | 10,4 | 11,9 | 13,8 % | 2,0 / 2,0 |
| `GET /api/cepas` | 3 / 3 | 9,6 | 10,4 | 8,1 % | 2,0 / 2,0 |
| `GET /api/cubas` | 13 / 13 | 29,4 | 25,0 | -14,9 % | 5,0 / 5,0 |
| `GET /api/cubas/{id}` | 12 / 12 | 30,1 | 21,7 | -28,1 % | 7,0 / 4,0 |
| `GET /api/cubas/{id}/historico` | 5 / 5 | 17,9 | 14,2 | -20,7 % | 5,0 / 5,0 |
| `GET /api/cubas/{id}/ml-prediction` | 2 / 2 | 19,6 | 17,0 | -12,9 % | 7,0 / 7,0 |
| `GET /api/dispositivos` | 9 / 9 | 15,4 | 11,6 | -24,7 % | 2,0 / 2,0 |
| `GET /api/dispositivos/{id}` | 3 / 3 | 14,1 | 14,0 | -0,4 % | 2,0 / 2,0 |
| `GET /api/empresa` | 10 / 10 | 12,0 | 11,2 | -7,1 % | 2,0 / 2,0 |
| `GET /api/intervenciones` | 9 / 9 | 12,3 | 11,8 | -4,2 % | 3,0 / 3,0 |
| `GET /api/intervenciones/contexto/{id}` | 2 / 2 | 15,2 | 14,1 | -7,3 % | 4,0 / 4,0 |
| `GET /api/intervenciones/{id}/eventos` | 7 / 7 | 15,9 | 15,3 | -3,3 % | 4,0 / 4,0 |
| `GET /api/materiales-cuba` | 2 / 2 | 11,7 | 12,6 | 7,7 % | 2,0 / 2,0 |
| `GET /api/mediciones-manuales` | 3 / 3 | 19,9 | 18,9 | -4,9 % | 4,0 / 4,0 |
| `GET /api/mediciones-manuales/contexto/{id}` | 2 / 2 | 14,2 | 11,4 | -19,7 % | 4,0 / 4,0 |
| `GET /api/mediciones-manuales/intervenciones/{id}` | 4 / 4 | 18,2 | 14,9 | -18,0 % | 4,5 / 4,5 |
| `GET /api/modelos-dispositivo` | 1 / 1 | 9,8 | 9,1 | -6,9 % | 2,0 / 2,0 |
| `GET /api/perfiles` | 9 / 9 | 11,4 | 9,0 | -20,8 % | 2,0 / 2,0 |
| `GET /api/perfiles/{id}` | 1 / 1 | 12,2 | 11,2 | -8,5 % | 4,0 / 4,0 |
| `GET /api/perfiles/{id}/versiones` | 6 / 6 | 13,5 | 13,2 | -2,2 % | 3,0 / 3,0 |
| `GET /api/plataforma/catalogos/cepas` | 1 / 1 | 6,1 | 8,3 | 34,3 % | 2,0 / 2,0 |
| `GET /api/plataforma/catalogos/materiales` | 1 / 1 | 6,3 | 8,1 | 28,9 % | 2,0 / 2,0 |
| `GET /api/plataforma/catalogos/modelos` | 1 / 1 | 6,0 | 8,7 | 43,8 % | 2,0 / 2,0 |
| `GET /api/plataforma/catalogos/roles` | 1 / 1 | 7,5 | 7,0 | -6,9 % | 2,0 / 2,0 |
| `GET /api/procesos` | 5 / 5 | 12,4 | 11,7 | -6,0 % | 2,0 / 2,0 |
| `GET /api/procesos/pagina` | 13 / 13 | 24,8 | 15,5 | -37,4 % | 3,0 / 3,0 |
| `GET /api/procesos/{id}` | 4 / 4 | 12,0 | 12,7 | 5,8 % | 2,0 / 2,0 |
| `GET /api/procesos/{id}/cinetica` | 3 / 3 | 27,5 | 22,0 | -20,1 % | 10,0 / 10,0 |
| `GET /api/procesos/{id}/comparacion` | 2 / 2 | 36,4 | 30,5 | -16,3 % | 9,0 / 9,0 |
| `GET /api/roles` | 1 / 1 | 8,9 | 8,4 | -6,4 % | 2,0 / 2,0 |
| `GET /api/usuarios` | 8 / 8 | 12,0 | 10,3 | -13,9 % | 2,0 / 2,0 |

## Escrituras y otras peticiones de acción

43 rutas. Mediana conjunta de las peticiones: 37,2 → 34,1 ms.

| Método y ruta | Muestras antes / después | Antes (ms) | Después (ms) | Cambio | SQL antes / después |
|---|---:|---:|---:|---:|---:|
| `DELETE /api/perfiles/{id}` | 8 / 8 | 27,4 | 24,9 | -9,1 % | 12,0 / 12,0 |
| `DELETE /api/usuarios/{id}/bodegas/{id}` | 2 / 2 | 33,5 | 46,4 | 38,5 % | 18,0 / 18,0 |
| `PATCH /api/alertas/{id}/atender` | 3 / 3 | 48,1 | 32,9 | -31,6 % | 16,0 / 15,0 |
| `PATCH /api/alertas/{id}/resolver` | 2 / 2 | 42,1 | 25,4 | -39,7 % | 15,0 / 13,0 |
| `PATCH /api/dispositivos/{id}` | 2 / 2 | 35,4 | 31,0 | -12,6 % | 9,5 / 9,0 |
| `PATCH /api/plataforma/clientes/{id}/estado` | 2 / 2 | 13,3 | 14,1 | 6,5 % | 4,0 / 4,0 |
| `PATCH /api/procesos/{id}/finalizar` | 11 / 11 | 40,4 | 30,3 | -24,8 % | 15,0 / 12,0 |
| `PATCH /api/usuarios/{id}/estado` | 1 / 1 | 34,1 | 35,2 | 3,2 % | 16,0 / 16,0 |
| `PATCH /api/usuarios/{id}/password` | 1 / 1 | 90,3 | 119,0 | 31,7 % | 13,0 / 13,0 |
| `PATCH /api/usuarios/{id}/rol` | 3 / 3 | 32,4 | 42,7 | 31,7 % | 17,0 / 16,0 |
| `POST /api/auth/login` | 11 / 11 | 65,3 | 65,6 | 0,4 % | 1,0 / 1,0 |
| `POST /api/auth/recuperar-password` | 2 / 2 | 2,2 | 2,7 | 22,0 % | 0,0 / 0,0 |
| `POST /api/bitacora` | 8 / 8 | 26,8 | 24,5 | -8,7 % | 10,0 / 10,0 |
| `POST /api/bodegas` | 2 / 2 | 21,7 | 26,7 | 23,5 % | 10,5 / 10,0 |
| `POST /api/cubas` | 2 / 2 | 19,5 | 22,5 | 15,1 % | 5,0 / 5,0 |
| `POST /api/cubas/{id}/restaurar-normalidad` | 2 / 2 | 73,2 | 42,6 | -41,8 % | 34,0 / 18,0 |
| `POST /api/cubas/{id}/simular-anomalia` | 2 / 2 | 252,6 | 215,2 | -14,8 % | 50,0 / 36,0 |
| `POST /api/dispositivos` | 1 / 1 | 26,4 | 23,4 | -11,2 % | 6,0 / 6,0 |
| `POST /api/dispositivos/desvincular` | 5 / 5 | 32,1 | 26,9 | -16,0 % | 11,0 / 11,0 |
| `POST /api/dispositivos/vincular` | 1 / 1 | 66,7 | 43,8 | -34,2 % | 12,0 / 12,0 |
| `POST /api/dispositivos/{id}/calibraciones` | 5 / 5 | 22,9 | 16,6 | -27,5 % | 5,0 / 5,0 |
| `POST /api/dispositivos/{id}/credenciales` | 5 / 5 | 27,9 | 21,3 | -23,8 % | 8,0 / 8,0 |
| `POST /api/empresa/ampliacion` | 6 / 6 | 20,7 | 17,8 | -13,9 % | 6,0 / 6,0 |
| `POST /api/intervenciones` | 26 / 26 | 49,9 | 45,7 | -8,4 % | 21,0 / 20,0 |
| `POST /api/intervenciones/{id}/eventos` | 12 / 12 | 44,1 | 43,5 | -1,3 % | 21,0 / 18,0 |
| `POST /api/mediciones-manuales` | 14 / 14 | 43,6 | 33,2 | -23,9 % | 15,0 / 15,0 |
| `POST /api/mediciones-manuales/{id}/anular` | 4 / 4 | 42,8 | 37,2 | -13,2 % | 16,0 / 16,0 |
| `POST /api/perfiles` | 3 / 3 | 29,9 | 41,3 | 37,8 % | 12,0 / 12,0 |
| `POST /api/plataforma/catalogos/cepas` | 1 / 1 | 8,7 | 11,1 | 27,1 % | 2,0 / 2,0 |
| `POST /api/plataforma/catalogos/materiales` | 1 / 1 | 10,7 | 9,8 | -7,8 % | 2,0 / 2,0 |
| `POST /api/plataforma/catalogos/modelos` | 2 / 2 | 8,4 | 9,4 | 12,4 % | 2,0 / 2,0 |
| `POST /api/plataforma/clientes` | 2 / 2 | 114,8 | 79,0 | -31,2 % | 8,0 / 8,0 |
| `POST /api/procesos/iniciar` | 7 / 7 | 36,4 | 30,0 | -17,6 % | 14,0 / 11,0 |
| `POST /api/usuarios` | 2 / 2 | 94,9 | 93,1 | -2,0 % | 14,0 / 14,0 |
| `POST /api/v2/telemetria` | 24 / 24 | 39,3 | 33,2 | -15,5 % | 27,0 / 27,0 |
| `PUT /api/bodegas/{id}` | 1 / 1 | 21,1 | 19,9 | -5,5 % | 8,0 / 8,0 |
| `PUT /api/empresa` | 18 / 18 | 30,9 | 25,1 | -18,9 % | 12,0 / 10,0 |
| `PUT /api/perfiles/{id}` | 8 / 8 | 35,8 | 39,6 | 10,7 % | 15,0 / 15,0 |
| `PUT /api/plataforma/catalogos/cepas/{id}` | 1 / 1 | 9,4 | 10,4 | 10,2 % | 3,0 / 3,0 |
| `PUT /api/plataforma/catalogos/materiales/{id}` | 1 / 1 | 9,7 | 12,2 | 25,7 % | 3,0 / 3,0 |
| `PUT /api/plataforma/catalogos/modelos/{id}` | 1 / 1 | 9,5 | 13,1 | 37,6 % | 3,0 / 3,0 |
| `PUT /api/plataforma/catalogos/roles/{id}` | 1 / 1 | 9,4 | 10,6 | 12,7 % | 3,0 / 3,0 |
| `PUT /api/usuarios/{id}/bodegas/{id}` | 3 / 3 | 38,9 | 36,6 | -5,9 % | 18,0 / 18,0 |

## Interpretación

Una variación negativa indica menor mediana. Se agrupan identificadores y parámetros de consulta de la misma ruta. Las filas con una o pocas muestras sirven como observación puntual y pueden variar entre ejecuciones. Los resultados tampoco miden las acciones ausentes de los casos ejecutados.

En producción, configurar el rol y el ámbito de cada transacción requiere ahora una consulta en lugar de dos. La prueba local usa el modo de test y no contabiliza ese ahorro remoto. El estado de acceso y las membresías se siguen leyendo en cada petición.
