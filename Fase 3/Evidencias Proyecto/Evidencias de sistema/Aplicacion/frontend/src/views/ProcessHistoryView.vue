<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ChevronRight, Warehouse } from 'lucide-vue-next'
import SkeletonBlock from '../components/SkeletonBlock.vue'
import TankSilhouette from '../components/TankSilhouette.vue'
import FermentationReadings from '../components/FermentationReadings.vue'
import api from '../services/api'

const route = useRoute()
const id = computed(() => route.params.id)
const cubaId = computed(() => route.params.cubaId || route.query.cuba)
const cubas = ref([]), procesos = ref([]), proceso = ref(null), eventos = ref([])
const busy = ref(true), error = ref(''), revision = ref(0)
const estados = { en_proceso: 'En curso', finalizada: 'Finalizada', detenida: 'Detenida', cancelada: 'Cancelada' }
const cuba = computed(() => cubas.value.find(row => String(row.id) === String(cubaId.value)))
const bodegas = computed(() => {
  const grupos = new Map()
  for (const row of cubas.value) {
    if (!grupos.has(row.bodega_id)) grupos.set(row.bodega_id, { id: row.bodega_id, nombre: row.bodega, cubas: [] })
    grupos.get(row.bodega_id).cubas.push(row)
  }
  return [...grupos.values()]
})
const fecha = value => value ? new Date(value).toLocaleString('es-CL', {dateStyle:'medium', timeStyle:'short'}) : 'Sin registro'
const duracion = computed(() => {
  const p = proceso.value
  if (!p?.fecha_inicio || (!p.fecha_real_fin && p.estado !== 'en_proceso')) return 'Sin registro'
  const horas = Math.floor(((p.fecha_real_fin ? Date.parse(p.fecha_real_fin) : Date.now()) - Date.parse(p.fecha_inicio)) / 3600000)
  return horas <= 0 ? 'Menos de una hora' : horas < 24 ? horas + ' h' : Math.floor(horas / 24) + ' d ' + horas % 24 + ' h'
})
watch([id, cubaId, revision], async (_, __, cleanup) => {
  const controller = new AbortController()
  cleanup(() => controller.abort())
  const options = { signal: controller.signal }
  busy.value = true
  error.value = ''
  proceso.value = null
  try {
    if (id.value) {
      const [detalle, bitacora] = await Promise.all([
        api.get('/api/procesos/' + id.value, options),
        api.get('/api/bitacora', { ...options, params: { fermentacion_id: id.value } })
      ])
      if (!controller.signal.aborted) {
        proceso.value = detalle.data
        eventos.value = bitacora.data.slice().reverse()
      }
    } else {
      const [archivo, lista] = await Promise.all([
        api.get('/api/procesos/archivo/cubas', options),
        cubaId.value ? api.get('/api/procesos', { ...options, params: { cuba_id: cubaId.value } }) : null
      ])
      if (controller.signal.aborted) return
      cubas.value = archivo.data
      if (cubaId.value && !cuba.value) throw new Error('Cuba no disponible.')
      procesos.value = (lista?.data || []).sort((a,b) =>
        Number(a.estado === 'en_proceso') - Number(b.estado === 'en_proceso') ||
        Date.parse(a.fecha_inicio) - Date.parse(b.fecha_inicio) || a.id - b.id)
    }
  } catch (err) {
    if (!controller.signal.aborted) error.value = typeof err.response?.data?.detail === 'string' ? err.response.data.detail : err.message
  } finally {
    if (!controller.signal.aborted) busy.value = false
  }
}, { immediate: true })
</script>

<template>
  <section class="archive">
    <RouterLink v-if="(id || cubaId) && !(id && busy)" class="back" :to="proceso ? {name:'TankHistory',params:{cubaId:proceso.cuba_id}} : '/procesos'">
      <ArrowLeft :size="16" /> {{ proceso ? 'Fermentaciones de ' + proceso.codigo_cuba : 'Todas las cubas' }}
    </RouterLink>
    <div v-if="busy" class="loading-layout" role="status" :aria-label="id ? 'Cargando ficha de fermentación' : cubaId ? 'Cargando fermentaciones de la cuba' : 'Cargando cubas'">
      <template v-if="id || cubaId">
        <SkeletonBlock v-if="id" width="12rem" height="1.5rem" />
        <header aria-hidden="true">
          <div class="title"><SkeletonBlock width="min(29rem, 86%)" height="clamp(2.35rem,4vw,3.6rem)" />
            <SkeletonBlock v-if="id" width="4rem" height="1.6rem" /></div>
          <p><SkeletonBlock width="13rem" height="1.2rem" /></p>
        </header>
      </template>
      <template v-if="id">
        <div class="facts" aria-hidden="true"><div v-for="field in ['Inicio','Duración','Volumen']" :key="field">
          <small>{{ field }}</small><SkeletonBlock :width="field === 'Inicio' ? '10rem' : '5rem'" height="1.25rem" />
        </div></div>
        <FermentationReadings />
      </template>
      <section v-else-if="cubaId" class="sheet" aria-hidden="true">
        <SkeletonBlock width="13rem" height="2rem" />
        <ul class="register"><li v-for="n in 3" :key="n"><div class="lot">
          <div class="sk-copy"><SkeletonBlock width="9rem" height="1.1rem" /><SkeletonBlock width="12rem" /></div>
          <div class="sk-copy" v-for="field in ['Inicio','Cierre']" :key="field"><small>{{ field }}</small><SkeletonBlock width="8rem" /></div>
          <SkeletonBlock width="4.7rem" height="1.6rem" /><ChevronRight :size="18" class="sk-icon" />
        </div></li></ul>
      </section>
      <template v-else>
        <header><h1>Historial</h1><p>Selecciona una cuba para consultar sus fermentaciones.</p></header>
        <section class="sheet" aria-hidden="true">
          <div class="group"><Warehouse :size="21" /><SkeletonBlock width="10rem" height="2rem" /><small><SkeletonBlock width="3.4rem" /></small></div>
          <ul class="directory"><li v-for="n in 6" :key="n"><div class="tank-row">
            <TankSilhouette :id="'cargando-'+n" class="vessel sk-icon" />
            <div class="sk-copy"><SkeletonBlock width="4.2rem" height="1.1rem" /><SkeletonBlock width="6.6rem" /></div>
            <ChevronRight class="arrow sk-icon" :size="17" />
          </div></li></ul>
        </section>
      </template>
    </div>
    <p v-else-if="error" role="alert">{{ error }} <button @click="revision++">Reintentar</button></p>
    <template v-else-if="proceso">
      <header><div class="title"><h1>{{ proceso.codigo_cuba }} · Fermentación #{{ proceso.id }}</h1><span class="status" :class="{active:proceso.estado === 'en_proceso'}">{{ estados[proceso.estado] || proceso.estado }}</span></div>
        <p>{{ [proceso.cepa_nombre, proceso.perfil_nombre].filter(Boolean).join(' · ') }}</p>
      </header>
      <dl class="facts">
        <div><dt>Inicio</dt><dd>{{ fecha(proceso.fecha_inicio) }}</dd></div>
        <div v-if="proceso.fecha_real_fin || proceso.estado !== 'en_proceso'"><dt>Cierre</dt><dd>{{ fecha(proceso.fecha_real_fin) }}</dd></div>
        <div><dt>Duración</dt><dd>{{ duracion }}</dd></div>
        <div><dt>Volumen</dt><dd>{{ proceso.volumen_litros != null ? Number(proceso.volumen_litros).toLocaleString('es-CL') + ' L' : 'Sin registro' }}</dd></div>
        <div v-if="proceso.brix_final != null"><dt>Brix al cierre</dt><dd>{{ proceso.brix_final }} °Bx</dd></div>
      </dl>
      <p v-if="proceso.motivo_cierre"><strong>Observaciones de cierre</strong> · {{ proceso.motivo_cierre }}</p>
      <FermentationReadings :key="proceso.id" :process="proceso" />
      <section v-if="eventos.length" class="sheet"><h2>Eventos del proceso</h2>
        <ol class="events"><li v-for="e in eventos" :key="e.id">
          <time>{{ fecha(e.timestamp) }}</time><div><strong>{{ e.type.replaceAll('_',' ') }}</strong><p>{{ e.message }}</p><small>{{ e.author }}<template v-if="e.dosis"> · Dosis {{ e.dosis }}</template></small></div>
        </li></ol>
      </section>
    </template>
    <template v-else-if="cuba">
      <header><h1>Fermentaciones de {{ cuba.codigo }}</h1><p>{{ cuba.bodega }}</p></header>
      <section class="sheet"><h2>{{ procesos.length }} {{ procesos.length === 1 ? 'fermentación' : 'fermentaciones' }}</h2>
        <ol v-if="procesos.length" class="register"><li v-for="p in procesos" :key="p.id">
          <RouterLink class="lot" :to="{name:'ProcessHistory',params:{id:p.id}}">
            <div><strong>Fermentación #{{ p.id }}</strong><small>{{ p.perfil_nombre || p.cepa_nombre || 'Sin perfil registrado' }}</small></div>
            <div><small>Inicio</small>{{ fecha(p.fecha_inicio) }}</div>
            <div><small>Cierre</small>{{ p.fecha_real_fin ? fecha(p.fecha_real_fin) : '—' }}</div>
            <span class="status" :class="{active:p.estado === 'en_proceso'}">{{ estados[p.estado] || p.estado }}</span><ChevronRight :size="18" />
          </RouterLink>
        </li></ol><p v-else>Esta cuba aún no tiene fermentaciones registradas.</p>
      </section>
    </template>
    <template v-else>
      <header><h1>Historial</h1><p>Selecciona una cuba para consultar sus fermentaciones.</p></header>
      <section class="sheet" v-for="grupo in bodegas" :key="grupo.id">
        <div class="group"><Warehouse :size="21" /><h2>{{ grupo.nombre }}</h2><small>{{ grupo.cubas.length }} cubas</small></div>
        <ul class="directory"><li v-for="t in grupo.cubas" :key="t.id">
          <RouterLink :to="{name:'TankHistory',params:{cubaId:t.id}}">
            <TankSilhouette :id="'archivo-'+t.id" class="vessel" />
            <div><strong>{{ t.codigo }}</strong><small>{{ t.total }} {{ t.total === 1 ? 'fermentación' : 'fermentaciones' }}</small></div>
            <span v-if="t.en_curso" class="status active">En curso</span><ChevronRight class="arrow" :size="17" />
          </RouterLink>
        </li></ul>
      </section>
      <p v-if="!bodegas.length">No hay cubas registradas en tus bodegas.</p>
    </template>
  </section>
</template>

<style scoped>
.loading-layout { display:grid; grid-template-columns:minmax(0,1fr); gap:inherit; }
.sk-copy { display:grid; min-width:0; gap:.35rem; }
.sk-icon { opacity:.22; }
.archive { max-width:90rem; margin-inline:auto; display:grid; grid-template-columns:minmax(0,1fr); gap:1.5rem; min-width:0; color:#30232a; }
h1,h2,p,dl,dd,ol,ul { margin:0; }
h1,h2 { font-family:var(--sidebar-display); font-weight:400; line-height:1.1; }
h1 { font-size:clamp(2.35rem,4vw,3.6rem); } h2 { font-size:clamp(1.7rem,2.5vw,2.15rem); }
header p,.sheet > p { margin-top:.65rem; color:#695d61; }
.sheet { min-width:0; background:#fffdf9; border:1px solid #dbd2cc; border-radius:14px; padding:clamp(1rem,2.4vw,2rem); }
.group,.title,.back { display:flex; align-items:center; gap:.8rem; flex-wrap:wrap; }
.group svg,.back { color:#763c51; }.group small { margin-left:auto; }
.directory,.register,.events { list-style:none; padding:0; margin-top:1.15rem; }
.directory { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,19rem),1fr)); column-gap:2rem; }
.directory a,.tank-row,.lot { display:flex; align-items:center; gap:.8rem; color:inherit; text-decoration:none; padding:.85rem .25rem; height:100%; box-sizing:border-box; }
.directory li,.register li,.events li { border-top:1px solid #ddd4cd; }
.directory a:hover,.lot:hover { background:#f6f0e9; }
.vessel { width:2.7rem; height:3.4rem; flex:none; }
.directory strong,.register strong { font-size:1.08rem; }
small,dt,time { color:#695d61; font-size:.83rem; }
.directory small,.lot small { display:block; margin:.25rem 0; }
.arrow { margin-left:auto; }
.status { font-size:.76rem; font-weight:650; color:#584d50; background:#eee9e4; padding:.3rem .55rem; border-radius:5px; width:fit-content; }
.active { background:#e1ecdf; color:#315737; }
.lot { display:grid; grid-template-columns:minmax(9rem,1.5fr) repeat(2,minmax(7rem,1fr)) 5.5rem auto; }
.back { width:fit-content; font-weight:600; text-underline-offset:3px; }
.facts { display:flex; flex-wrap:wrap; gap:1.2rem 3rem; padding:1.2rem 0; border-block:1px solid #dbd2cc; }
dd { margin-top:.35rem; font-weight:600; font-variant-numeric:tabular-nums; }
.events li { display:flex; gap:1rem 2rem; padding:1rem 0; flex-wrap:wrap; }
.events p { margin:.25rem 0; overflow-wrap:anywhere; }
@media(max-width:760px) { .lot { grid-template-columns:1fr 1fr; }.lot > div:first-child {grid-column:1/-1}.lot svg {justify-self:end;} }
</style>
