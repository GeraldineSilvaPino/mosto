"""
Esquemas Pydantic para validación y serialización de datos de la API MOSTO.
Capa DTO (Data Transfer Objects).
"""
from typing import Optional, List, Any, Dict, Literal
from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, model_validator


# ==========================================
# 1. DTOs DE INGESTA IOT (Microcontroladores)
# Compatible con tempsensmosto.ino y esp86xyz.ino
# ==========================================

class TelemetriaESP32In(BaseModel):
    """
    Carga útil esperada desde tempsensmosto.ino (ESP32 Nodo Cuba)
    Sensores: DS18B20 (vino), DHT22 (ambiente), PH-4502C (pH con divisor 2.0x)
    """
    mac_address: str = Field(..., example="C8:F0:9E:4B:82:10", description="MAC física del ESP32")
    cuba_id: Optional[int] = Field(None, example=1, description="ID de la cuba (opcional si ya está asignado en DB)")
    proceso_id: Optional[int] = Field(None, gt=0)
    temperatura_vino: float = Field(..., example=18.45, description="Temperatura del mosto/vino en °C (DS18B20)")
    temperatura_ambiente: Optional[float] = Field(None, example=21.20, description="Temperatura ambiental en °C (DHT22)")
    humedad_ambiente: Optional[float] = Field(None, example=65.0, description="Humedad relativa en % (DHT22)")
    voltaje_ph: Optional[float] = Field(None, example=2.45, description="Voltaje PO de sonda PH-4502C para calibrar")
    ph: Optional[float] = Field(None, ge=0, le=14, example=3.45, description="pH directo si el sensor ya viene calibrado")
    bateria_voltaje: Optional[float] = Field(None, ge=0, le=99.99, example=3.92, description="Voltaje batería Li-Po (V)")
    rssi: Optional[int] = Field(None, ge=-32768, le=0, example=-68, description="Intensidad de señal Wi-Fi en dBm")


class TelemetriaESP8266In(BaseModel):
    """
    Carga útil esperada desde esp86xyz.ino (ESP8266 Flotador Hidrómetro)
    Sensor: MPU-6050 (Acelerómetro I2C para inclinación / densidad / °Brix)
    """
    mac_address: str = Field(..., example="5C:CF:7F:12:34:56", description="MAC física del ESP8266")
    cuba_id: Optional[int] = Field(None, example=1, description="ID de la cuba (opcional si ya está asignado)")
    proceso_id: Optional[int] = Field(None, gt=0)
    angulo_tilt: Optional[float] = Field(None, example=43.20, description="Ángulo de inclinación en grados respecto a Z")
    ax: Optional[float] = Field(None, example=0.045, description="Aceleración en X (g)")
    ay: Optional[float] = Field(None, example=0.680, description="Aceleración en Y (g)")
    az: Optional[float] = Field(None, example=0.730, description="Aceleración en Z (g)")
    temp_vino: Optional[float] = Field(None, example=18.30, description="Temperatura interna del flotador (°C)")
    brix: Optional[float] = Field(None, ge=0, le=100, example=22.50, description="°Brix directo si el nodo ya lo calculó")
    densidad_sg: Optional[float] = Field(None, example=1.0940, description="Gravedad específica directa (SG)")
    bateria_voltaje: Optional[float] = Field(None, ge=0, le=99.99, example=3.85, description="Voltaje batería Li-Po (V)")
    rssi: Optional[int] = Field(None, ge=-32768, le=0, example=-72, description="Intensidad de señal Wi-Fi en dBm")


class TelemetriaProcesadaOut(BaseModel):
    temperatura_vino: Optional[float] = None
    temperatura_ambiente: Optional[float] = None
    humedad_ambiente: Optional[float] = None
    ph: Optional[float] = None
    angulo_tilt: Optional[float] = None
    brix: Optional[float] = None
    densidad_sg: Optional[float] = None
    bateria_pct: Optional[int] = None
    calidad_wifi: Optional[str] = None


class TelemetriaRespuestaOut(BaseModel):
    status: str = Field(..., example="ok")
    mensaje: str = Field(..., example="Telemetría registrada y calibrada con éxito")
    lectura_id: int
    cuba_id: Optional[int] = None
    proceso_id: Optional[int] = None
    timestamp: datetime
    valores_procesados: TelemetriaProcesadaOut


# ==========================================
# 2. DTOs PARA EL FRONTEND (Vistas Vue 3)
# ==========================================

class LecturaOut(BaseModel):
    id: int
    dispositivo_id: Optional[int] = None
    timestamp: datetime
    temp_mosto: Optional[float] = None
    temp_ambiente: Optional[float] = None
    densidad_sg: Optional[float] = None
    brix: Optional[float] = None
    ph: Optional[float] = None
    origen_dato: Optional[str] = "sensor_iot"

    class Config:
        from_attributes = True


class MLPredictionOut(BaseModel):
    """Predicción de Machine Learning para parada temprana de fermentación."""
    riesgo_pct: Optional[float] = Field(..., example=85.4, description="Riesgo estimado; null cuando no hay modelo aplicable")
    ultima_muestra_ml: Optional[datetime] = None
    metodo: str = "legacy_experimental"
    pendiente_unidad: str = "muestra"
    riesgo_instantaneo_pct: Optional[float] = None
    estado_ia: str = Field(..., example="CRITICO", description="Estado IA: NORMAL, ADVERTENCIA, CRITICO, RECOLECTANDO_DATOS, FINALIZADA")
    alerta_ia: bool = Field(..., example=True, description="Indica si el modelo disparó o debe disparar alerta")
    mensaje: str = Field(..., example="Predicción IA: Riesgo crítico de parada...", description="Diagnóstico textual explicativo")
    brix_suavizado: Optional[float] = Field(None, example=14.5, description="Promedio móvil de las últimas lecturas de °Brix")
    temp_suavizada: Optional[float] = Field(None, example=31.2, description="Promedio móvil de las últimas lecturas de temperatura")
    pendiente_brix_ventana: Optional[float] = Field(None, example=-0.002, description="Pendiente de caída de azúcar en la ventana")
    pendiente_temp_ventana: Optional[float] = Field(None, example=0.25, description="Pendiente térmica en la ventana")
    turbulencia_brix_std: Optional[float] = Field(None, example=0.03, description="Desviación estándar de °Brix en la ventana")


class CubaEstadoIn(BaseModel):
    estado_operativo: Literal["disponible", "en_uso", "mantencion", "fuera_servicio"]


class CubaCreateIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    bodega_id: int = Field(gt=0)
    codigo_cuba: str = Field(min_length=1, max_length=50)
    capacidad_lts: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    ubicacion_en_bodega: str = Field(min_length=1, max_length=50)
    material_id: int = Field(gt=0)
    fecha_instalacion: date
    estado_operativo: Literal["disponible", "en_uso", "mantencion", "fuera_servicio"] = "disponible"


class CubaOut(BaseModel):
    esp32_fijo_id: Optional[int] = None
    escenarios_demo: bool = False
    material_id: Optional[int] = None
    fecha_instalacion: Optional[date] = None
    bodega_id: Optional[int] = None
    id: int
    codigo_cuba: str
    nombre: Optional[str] = None
    capacidad_lts: Optional[float] = None
    ubicacion_en_bodega: Optional[str] = None
    estado_operativo: str
    
    # Proceso de fermentación activo
    nombre_perfil_aplicado: Optional[str] = None
    origen_ultima_lectura: Optional[str] = None
    perfil_activo_id: Optional[int] = None
    proceso_activo_id: Optional[int] = None
    variedad: Optional[str] = None
    lote: Optional[str] = None
    volumen_actual_lts: Optional[float] = None
    dia_fermentacion: Optional[int] = None
    dias_estimados: Optional[int] = None
    fecha_estimada_fin: Optional[datetime] = None
    lectura_vigente_hasta: Optional[datetime] = None
    temp_min_perfil: Optional[float] = None
    temp_max_perfil: Optional[float] = None
    
    # Métricas en tiempo real calculadas de la última lectura
    ultima_temperatura: Optional[float] = None
    ultimos_brix: Optional[float] = None
    mediciones_por_canal: dict = Field(default_factory=dict)
    ph_min_perfil: Optional[float] = None
    ph_max_perfil: Optional[float] = None
    ultimo_ph: Optional[float] = None
    ultima_lectura_timestamp: Optional[datetime] = None

    # Predicción de Machine Learning (Parada de Fermentación)
    prediccion_ml: Optional[MLPredictionOut] = None

    class Config:
        from_attributes = True


class SimulacionAnomaliaOut(BaseModel):
    status: str = Field(..., example="ok")
    mensaje: str = Field(..., example="Anomalía de parada de fermentación simulada con éxito")
    cuba_id: int
    proceso_id: Optional[int] = None
    lecturas_inyectadas: int
    prediccion_ml: MLPredictionOut


class HistoricoCubaOut(BaseModel):
    as_of: Optional[datetime] = None
    observation_as_of: Optional[datetime] = None
    simulation_clock: Optional[dict] = None
    truncated: bool = False
    timezone: str = "UTC"
    cuba_id: int
    nombre_cuba: str
    proceso_id: Optional[int] = None
    rango_horas: int
    total_muestras: int
    timestamps: List[str]
    origenes: List[Optional[str]] = []
    temperaturas_vino: List[Optional[float]]
    grados_brix: List[Optional[float]]
    densidades_sg: List[Optional[float]] = Field(default_factory=list)
    valores_ph: List[Optional[float]]
    # Compatibilidad directa con datasets de Chart.js (CubaDetailView.vue)
    labels: List[str] = []
    temp: List[Optional[float]] = []
    brix: List[Optional[float]] = []


# ==========================================
# 3. DTOs PARA GESTIÓN DE ALERTAS
# ==========================================

class AlertaAtenderIn(BaseModel):
    usuario_id: Optional[int] = Field(default=None, description="Compatibilidad; el actor se obtiene del token autenticado")
    nota: Optional[str] = Field(None, max_length=4000, description="Observaciones técnicas iniciales al atender la alerta")


class AlertaResolverIn(BaseModel):
    usuario_id: Optional[int] = Field(default=None, description="Compatibilidad; el actor se obtiene del token autenticado")
    nota_resolucion: Optional[str] = Field(None, max_length=4000, description="Nota técnica o acción correctiva aplicada en terreno")


class AlertasMetricasOut(BaseModel):
    total_alertas: int = Field(..., description="Total histórico de incidencias registradas")
    alertas_activas: int = Field(..., description="Total de alertas actualmente en curso (pendientes + atendidas)")
    alertas_criticas: int = Field(..., description="Alertas críticas activas en curso")
    total_resueltas: int = Field(..., description="Total de alertas resueltas")
    mttr_promedio_minutos: Optional[float] = Field(..., description="MTTR en minutos; null sin casos válidos")
    muestras_mttr: int = 0
    resueltas_sin_tiempos_validos: int = 0
    condiciones_sin_recuperacion: int = 0
    tasa_resolucion_pct: float = Field(..., description="Porcentaje de incidencias resueltas sobre el total")


class AlertaOut(BaseModel):
    bodega_id: Optional[int] = None
    resuelta_por: Optional[int] = None
    resolvedor_nombre: Optional[str] = None
    version_regla: Optional[str] = None
    origen: Optional[str] = None
    inicio_condicion: Optional[datetime] = None
    fin_condicion: Optional[datetime] = None
    ultima_observacion: Optional[datetime] = None
    estado_condicion: Optional[str] = None
    evidencia: Optional[dict] = None
    id: int
    dispositivo_id: Optional[int] = None
    fermentacion_id: Optional[int] = None
    cuba_id: Optional[int] = None
    cuba_codigo: Optional[str] = None
    cuba_nombre: Optional[str] = None
    variedad: Optional[str] = None
    sensor_tipo: Optional[str] = None
    
    # Datos de la alerta y severidad
    tipo_alerta: str
    severidad: str
    estado: str
    met_dispar: Optional[str] = None
    titulo: Optional[str] = None
    descripcion: Optional[str] = None
    
    # Fechas y auditoría (cumplimiento restricción ck_alerta_atencion)
    timestamp: datetime
    atendida_por: Optional[int] = None
    operador_nombre: Optional[str] = None
    fecha_atencion: Optional[datetime] = None
    fecha_resolucion: Optional[datetime] = None
    nota_atencion: Optional[str] = None
    nota_resolucion: Optional[str] = None

    class Config:
        from_attributes = True



# ==========================================
# 4. DTOs PARA CICLO DE VIDA DE PROCESOS
# ==========================================

class ProcesoIniciarIn(BaseModel):
    cuba_id: int = Field(..., gt=0)
    volumen_litros: float = Field(..., gt=0, allow_inf_nan=False)
    perfil_id: Optional[int] = None
    cepa_id: Optional[int] = None
    brix_inicial: Optional[float] = 24.5
    brix_objetivo: Optional[float] = 1.0
    densidad_inicial_sg: Optional[float] = 1.1000
    dias_estimados: Optional[int] = Field(14, ge=3, le=45)


class ProcesoFinalizarIn(BaseModel):
    estado: Literal["finalizada", "detenida", "cancelada"] = "finalizada"
    densidad_final_sg: Optional[Decimal] = Field(None, gt=0, max_digits=6, decimal_places=4)
    brix_final: Optional[Decimal] = Field(None, ge=0, max_digits=5, decimal_places=2)
    motivo: Optional[str] = None


class ProcesoOut(BaseModel):
    densidad_cierre: Optional[float] = None
    brix_final: Optional[float] = None
    motivo_cierre: Optional[str] = None
    id: int
    cuba_id: int
    codigo_cuba: Optional[str] = None
    perfil_id: Optional[int] = None
    perfil_nombre: Optional[str] = None
    perfil_snapshot: Optional[Dict[str, Any]] = None
    cepa_nombre: Optional[str] = None
    volumen_litros: Optional[float] = None
    brix_inicial: Optional[float] = None
    brix_objetivo: Optional[float] = None
    densidad_inicial_sg: Optional[float] = None
    densidad_final_sg: Optional[float] = None
    estado: str
    fecha_inicio: Optional[datetime] = None
    fecha_estimada_fin: Optional[datetime] = None
    fecha_real_fin: Optional[datetime] = None
    dia_fermentacion: Optional[int] = None

    class Config:
        from_attributes = True



# ==========================================
# 5. DTOs PARA DEVICE HUB E INVENTARIO IoT
# ==========================================

class DispositivoVincularIn(BaseModel):
    dispositivo_id: int
    cuba_id: int


class DispositivoDesvincularIn(BaseModel):
    dispositivo_id: int


EstadoDispositivo = Literal["activo", "inactivo", "mantencion"]


class DispositivoEdicionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    estado: EstadoDispositivo
    firmware: Optional[str] = Field(max_length=50)
    confirmar_asignacion_id: Optional[int] = Field(None, gt=0)


class DispositivoOut(BaseModel):
    fixedInstallation: bool = False
    estado: EstadoDispositivo
    asignacion_id: Optional[int] = None
    id: int
    code: str
    name: str
    mac: str
    model: str
    sensorType: str
    sensorLabel: str
    assignedCubaId: Optional[int] = None
    assignedCubaCode: Optional[str] = None
    assignedCubaName: Optional[str] = None
    status: str  # online | offline | maintenance
    statusLabel: str
    signalRssi: Optional[int] = None
    signalQuality: Optional[str] = None
    powerSource: Optional[str] = "mains"
    batteryLevel: Optional[int] = None
    batteryVoltage: Optional[float] = None
    networkState: Optional[str] = None
    statusObservedAt: Optional[datetime] = None
    firmware: Optional[str] = "v2.4.1"
    lastTelemetry: Optional[str] = None
    ultima_conexion: Optional[datetime] = None
    source: Optional[str] = None
    lastReadingValue: Optional[str] = None

    class Config:
        from_attributes = True


# ==========================================
# 6. DTOs PARA PERFILES DE FERMENTACIÓN (TASK-BE-06B)
# ==========================================

class PerfilCreateIn(BaseModel):
    model_config = {"allow_inf_nan": False, "str_strip_whitespace": True}
    """Payload de entrada para creación de un perfil de fermentación."""
    nomb_perfil: str = Field(..., min_length=2, max_length=100, example="Tinto Robusto & Guarda", description="Nombre descriptivo del perfil")
    temp_min: float = Field(..., example=18.0, description="Temperatura mínima óptima en °C")
    temp_max: float = Field(..., example=28.0, description="Temperatura máxima óptima en °C")
    ph_min: Optional[float] = Field(3.20, ge=0, le=14, example=3.20, description="pH mínimo aceptable")
    ph_max: Optional[float] = Field(3.80, ge=0, le=14, example=3.80, description="pH máximo aceptable")
    brix_caida_min_dia: Optional[float] = Field(1.50, ge=0, example=1.50, description="Caída mínima diaria esperada en °Brix")
    cepa_id: int = Field(..., example=1, description="ID de la cepa vinífera asociada")
    bodega_id: int = Field(..., example=1, description="ID de la bodega")
    activo: Optional[bool] = Field(True, description="Indica si el perfil está habilitado para ser asignado")

    @model_validator(mode="after")
    def validar_rangos(self):
        if self.temp_min is not None and self.temp_max is not None and self.temp_min > self.temp_max:
            raise ValueError("temp_min no puede ser mayor que temp_max (ck_perfil_temp)")
        if self.ph_min is not None and self.ph_max is not None and self.ph_min > self.ph_max:
            raise ValueError("ph_min no puede ser mayor que ph_max (ck_perfil_ph)")
        return self


class PerfilUpdateIn(BaseModel):
    model_config = {"allow_inf_nan": False, "str_strip_whitespace": True}
    expected_revision: Optional[int] = Field(None, ge=1)
    """Payload de entrada para modificación parcial o total de un perfil de fermentación."""
    nomb_perfil: Optional[str] = Field(None, min_length=2, max_length=100, example="Tinto Robusto & Guarda Modificado")
    temp_min: Optional[float] = Field(None, example=19.0, description="Temperatura mínima óptima en °C")
    temp_max: Optional[float] = Field(None, example=27.5, description="Temperatura máxima óptima en °C")
    ph_min: Optional[float] = Field(None, ge=0, le=14, example=3.10, description="pH mínimo aceptable")
    ph_max: Optional[float] = Field(None, ge=0, le=14, example=3.70, description="pH máximo aceptable")
    brix_caida_min_dia: Optional[float] = Field(None, ge=0, example=1.80, description="Caída diaria esperada de azúcar")
    cepa_id: Optional[int] = Field(None, example=1)
    bodega_id: Optional[int] = Field(None, example=1)
    activo: Optional[bool] = Field(None, example=True)

    @model_validator(mode="after")
    def validar_rangos(self):
        if self.temp_min is not None and self.temp_max is not None and self.temp_min > self.temp_max:
            raise ValueError("temp_min no puede ser mayor que temp_max (ck_perfil_temp)")
        if self.ph_min is not None and self.ph_max is not None and self.ph_min > self.ph_max:
            raise ValueError("ph_min no puede ser mayor que ph_max (ck_perfil_ph)")
        return self


class PerfilOut(BaseModel):
    """DTO de salida para perfiles de fermentación con bandas térmicas y de acidez."""
    id: int
    nomb_perfil: str
    revision: int = 1
    temp_min: Optional[float] = None
    temp_max: Optional[float] = None
    ph_min: Optional[float] = None
    ph_max: Optional[float] = None
    brix_caida_min_dia: Optional[float] = None
    activo: bool
    bodega_id: Optional[int] = None
    bodega_nombre: Optional[str] = None
    cepa_id: Optional[int] = None
    cepa_nombre: Optional[str] = None
    crit_min: Optional[float] = None
    crit_max: Optional[float] = None

    class Config:
        from_attributes = True


# ==========================================
# 7. DTOs PARA AUTENTICACIÓN Y SEGURIDAD (Módulo 1)
# ==========================================

class LoginIn(BaseModel):
    email: Optional[str] = Field(None, example="enologo@mosto.cl")
    username: Optional[str] = Field(None, example="enologo@mosto.cl")
    password: str = Field(..., min_length=1, example="vinacura2024")
    remember_me: Optional[bool] = False
    rememberMe: Optional[bool] = False


class MembershipOut(BaseModel):
    bodega_id: int
    bodega_nombre: str
    role: str


class UserAuthPayload(BaseModel):
    platform_admin: bool = False
    id: int
    name: str
    email: str
    role: str
    winery: str
    avatarInitial: str
    memberships: List[MembershipOut] = Field(default_factory=list)
    company_admin: bool = False


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserAuthPayload


class PasswordResetIn(BaseModel):
    email: str = Field(..., example="enologo@mosto.cl")


# ==========================================
# 8. DTOs PARA GESTIÓN DE USUARIOS Y ROLES (Módulo 5)
# ==========================================

class UsuarioOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    active: bool
    phone: Optional[str] = None
    created_at: Optional[datetime] = None
    memberships: List[MembershipOut] = Field(default_factory=list)

    class Config:
        from_attributes = True


class UsuarioCreateIn(BaseModel):
    name: str = Field(..., min_length=2, example="Andrea Muñoz")
    email: str = Field(..., example="andrea.munoz@vinamosto.cl")
    role: str = Field(..., example="operador") # admin | enologo | operador | operario
    password: str = Field(..., min_length=12, max_length=256)
    phone: Optional[str] = None
    bodega_id: Optional[int] = Field(None, example=5)


class UsuarioPasswordIn(BaseModel):
    password: str = Field(..., min_length=12, max_length=256)


class UsuarioUpdateRolIn(BaseModel):
    role: str = Field(..., example="enologo")
    bodega_id: Optional[int] = Field(None, gt=0)


class UsuarioUpdateEstadoIn(BaseModel):
    active: bool


# ==========================================
# 9. DTOs PARA CONFIGURACIÓN DE EMPRESA Y SAAS (Módulo 5)
# ==========================================

class SaasQuotaDTO(BaseModel):
    planName: str
    billingCycle: str
    status: str
    usedCubas: int
    maxCubas: int
    usedUsers: int
    maxUsers: int


class EmpresaOut(BaseModel):
    brandName: str
    facility: str
    valley: str
    logoUrl: Optional[str] = ""
    taxId: str
    legalName: str
    taxCategory: str
    address: str
    region: str
    contactEmail: str
    contactPhone: str
    dailyEnologyReport: bool
    smsCriticalAlerts: bool
    saasQuota: SaasQuotaDTO


class EmpresaUpdateIn(BaseModel):
    brandName: Optional[str] = None
    facility: Optional[str] = None
    valley: Optional[str] = None
    logoUrl: Optional[str] = None
    taxId: Optional[str] = None
    legalName: Optional[str] = None
    taxCategory: Optional[str] = None
    address: Optional[str] = None
    region: Optional[str] = None
    contactEmail: Optional[str] = None
    contactPhone: Optional[str] = None
    dailyEnologyReport: Optional[bool] = None
    smsCriticalAlerts: Optional[bool] = None


class AmpliacionCuotaIn(BaseModel):
    extra_cubas: int = Field(..., ge=1, le=100, example=6)


# ==========================================
# 10. DTOs PARA BITÁCORA ENOLÓGICA (Módulo 4)
# ==========================================

TIPOS_INTERVENCION_BODEGA = {"adicion_nutrientes", "inoculacion_levadura", "control_temperatura", "remontaje", "trasiego"}


class BitacoraCreateIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    alerta_id: Optional[int] = Field(default=None, gt=0)
    fermentacion_id: Optional[int] = Field(default=None, gt=0)
    type: str = Field(..., example="nota") # nota | alerta | config | lectura
    cuba: Optional[str] = Field("general", example="cuba-01")
    message: str = Field(..., min_length=2, example="Remontaje realizado.")
    author: Optional[str] = Field("Sistema", example="María González")
    dosis: Optional[str] = Field(None, max_length=100, example="35 mg/L")

    @model_validator(mode="after")
    def validar_intervencion(self):
        self.type = self.type.lower()
        if self.type not in {"nota", "alerta", "config", "lectura"} | TIPOS_INTERVENCION_BODEGA:
            raise ValueError("Selecciona un tipo de entrada del catálogo de bitácora")
        if self.type in TIPOS_INTERVENCION_BODEGA and not self.dosis:
            raise ValueError("Indica la dosis o cantidad aplicada")
        return self


class BitacoraOut(BaseModel):
    alerta_id: Optional[int] = None
    fermentacion_id: Optional[int] = None
    id: int
    type: str
    timestamp: datetime
    cuba: str
    message: str
    author: str
    dosis: Optional[str] = None

    class Config:
        from_attributes = True


# ==========================================
# 11. DTOs PARA REGISTRO DE DISPOSITIVOS IOT (Módulo 4)
# ==========================================

class DispositivoCreateIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    firmware: Optional[str] = Field(None, max_length=50)
    estado: EstadoDispositivo = "activo"
    modelId: Optional[int] = Field(None, gt=0)
    code: str = Field(..., example="ESP32-CB05-TEMP")
    name: str = Field(..., example="Nodo Térmico Cuba 05")
    mac: str = Field(..., pattern=r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$", example="24:6F:28:AB:CD:EF")
    model: Optional[str] = Field("ESP32-WROOM-32D", example="ESP32-WROOM-32D")
    sensorType: str = Field(..., example="DS18B20") # DS18B20 | MPU-6050 | PH-4502C | DUAL
    cubaId: Optional[Any] = Field(None, example=1)
    powerSource: Optional[str] = Field("mains", example="mains")
    samplingInterval: Optional[str] = Field("1 min", example="1 min")
    notes: Optional[str] = Field(None, example="Instalado en vendimia 2026.")


# ==========================================
# 12. DTOs DE CATÁLOGOS MAESTROS
# ==========================================

class CepaOut(BaseModel):
    id: int
    name: str
    tipo_uva: Optional[str] = None

    class Config:
        from_attributes = True


class TipoMaterialCubaOut(BaseModel):
    id: int
    nombre: str

    class Config:
        from_attributes = True
