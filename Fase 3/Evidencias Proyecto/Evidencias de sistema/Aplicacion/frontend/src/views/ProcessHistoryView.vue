<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import masterService from '../services/masterService'
import cubaService from '../services/cubaService'
import api from '../services/api'
import CurveComparisonPanel from '../components/CurveComparisonPanel.vue'
import ManualMeasurementsPanel from '../components/ManualMeasurementsPanel.vue'
import InterventionsPanel from '../components/InterventionsPanel.vue'

const route = useRoute()
const router = useRouter()
const cuba = computed({
  get: () => Number(route.query.cuba) || '',
  set: value => router.replace({ query: { ...route.query, cuba: value || undefined } })
})
const processes = ref([]), process = ref(null), error = ref(''), listError = ref(''), busy = ref(false)
const revision = ref(0)
const filter = ref('todos'), selected = computed(() => String(route.params.id || ''))
const bodega = ref(''), cepa = ref(''), desde = ref(''), hasta = ref('')
const bodegas = ref([]), cubas = ref([]), cepas = ref([]), catalogError = ref('')
const offset = ref(0), total = ref(0), limit = 20
const listBusy = ref(false)
const estados = {en_proceso: "En curso", finalizada: "Finalizada", detenida: "Detenida", cancelada: "Cancelada"}
const destinos = computed(() => cubas.value.filter(t => !bodega.value || t.bodega_id === bodega.value))
function limiteFecha(dia, dias = 0) {
  if (!dia) return undefined
  const instante = new Date(dia + 'T00:00:00')
  instante.setDate(instante.getDate() + dias)
  return instante.toISOString()
}
async function cargarFiltros() {
  catalogError.value = ''
  try {
    const resultados = await Promise.all([masterService.listarBodegas(), cubaService.listarCubas({ incluirPrediccion: false }), masterService.listarCepas()])
    ;[bodegas.value, cubas.value, cepas.value] = resultados
  } catch (err) { catalogError.value = err.message }
}
const date = value => value ? new Date(value).toLocaleString('es-CL') : 'Sin registro'
const detail = err => typeof err.response?.data?.detail === 'string' ? err.response.data.detail : (err.message || 'No se pudo consultar. Reintenta.')
let generation = 0, controller, listController
async function loadList() {
  listController?.abort(); const current = new AbortController(); listController = current
  listError.value = ''
  listBusy.value = true
  processes.value = []
  try {
    const grupo = ['activos', 'cerrados'].includes(filter.value) ? filter.value : 'todos'
    const params = { grupo, limit, offset: offset.value, estado: grupo === 'todos' && filter.value !== 'todos' ? filter.value : undefined,
      bodega_id: bodega.value || undefined, cuba_id: cuba.value || undefined, cepa_id: cepa.value || undefined,
      desde: limiteFecha(desde.value), hasta: limiteFecha(hasta.value, 1) }
    const response = await api.get('/api/procesos/pagina', { signal: current.signal, params })
    if (!current.signal.aborted) { processes.value = response.data.items; total.value = response.data.total }
  } catch (err) { if (!current.signal.aborted) listError.value = detail(err) }
  finally { if (!current.signal.aborted) listBusy.value = false }
}
async function loadProcess() {
  const token = ++generation
  controller?.abort(); controller = new AbortController()
  process.value = null; error.value = ''; busy.value = false
  if (!selected.value) return
  if (!/^[1-9]\d*$/.test(selected.value) || !Number.isSafeInteger(Number(selected.value))) {
    error.value = 'Identificador de proceso inválido.'; return
  }
  busy.value = true
  try {
    const response = await api.get(`/api/procesos/${selected.value}`, { signal: controller.signal })
    if (token === generation) process.value = response.data
  } catch (err) { if (token === generation) error.value = detail(err) }
  finally { if (token === generation) busy.value = false }
}
watch(selected, loadProcess, { immediate: true })
cargarFiltros()
watch([filter, bodega, cuba, cepa, desde, hasta], () => { offset.value = 0; loadList() }, { immediate: true })
watch(offset, loadList)
onBeforeUnmount(() => { generation++; controller?.abort(); listController?.abort() })
</script>

<template>
  <main class="process-history">
    <h1>Historial de procesos</h1>
    <div class="controls">
      <label>Mostrar<select v-model="filter"><option value="todos">Todos</option><option value="cerrados">Cerrados</option><option value="activos">Activos</option><option value="finalizada">Finalizados</option><option value="detenida">Detenidos</option><option value="cancelada">Cancelados</option></select></label>
      <label>Bodega<select v-model="bodega" @change="cuba = ''"><option value="">Todas</option><option v-for="b in bodegas" :key="b.id" :value="b.id">{{ b.nombre }}</option></select></label>
      <label>Cuba<select v-model="cuba"><option value="">Todas</option><option v-for="t in destinos" :key="t.id" :value="t.id">{{ t.codigo_cuba }}</option></select></label>
      <label>Variedad<select v-model="cepa"><option value="">Todas</option><option v-for="v in cepas" :key="v.id" :value="v.id">{{ v.name }}</option></select></label>
      <label>Inicio desde<input class="date-control" type="date" v-model="desde" :max="hasta || undefined"></label>
      <label>Inicio hasta<input class="date-control" type="date" v-model="hasta" :min="desde || undefined"></label>
      <button @click="revision++; loadList(); loadProcess()">Actualizar</button>
    </div>
    <p v-if="catalogError" role="alert">{{ catalogError }} <button @click="cargarFiltros">Reintentar</button></p>
    <div v-if="total > limit || offset" class="controls">
      <button :disabled="!offset" @click="offset -= limit">Anterior</button>
      <span>{{ offset + 1 }}–{{ Math.min(total, offset + limit) }} de {{ total }} procesos</span>
      <button :disabled="offset + limit >= total" @click="offset += limit">Siguiente</button>
    </div>
    <div v-if="!listError && (processes.length || listBusy)" :aria-busy="listBusy" class="lista-procesos" tabindex="0" aria-label="Fermentaciones por bodega">
      <table><caption>Fermentaciones<span v-if="processes.length"> · {{ total }}</span></caption>
        <thead><tr><th>Cuba y lote</th><th>Variedad</th><th>Perfil</th><th>Volumen</th><th>Inicio</th><th>Cierre</th><th>Estado</th></tr></thead>
        <tbody v-if="listBusy && !processes.length" aria-label="Cargando fermentaciones">
          <tr v-for="row in 3" :key="row"><td v-for="col in 7" :key="col"><LoadingSkeleton layout="line" aria-hidden="true" /></td></tr>
        </tbody>
        <tbody v-else><tr v-for="lote in processes" :key="lote.id">
          <th scope="row"><RouterLink :to="{ name: 'ProcessHistory', params: { id: lote.id }, query: route.query }" :aria-current="String(lote.id) === selected ? 'page' : undefined">{{ lote.codigo_cuba }} · #{{ lote.id }}</RouterLink></th>
          <td>{{ lote.cepa_nombre || 'Sin registro' }}</td><td>{{ lote.perfil_nombre || 'Sin registro' }}</td>
          <td>{{ lote.volumen_litros != null ? lote.volumen_litros + ' L' : 'Sin registro' }}</td><td>{{ date(lote.fecha_inicio) }}</td>
          <td>{{ lote.fecha_real_fin ? date(lote.fecha_real_fin) : '—' }}</td>
          <td :class="{ activo: lote.estado === 'en_proceso' }">{{ estados[lote.estado] || lote.estado }}</td>
        </tr></tbody>
      </table>
    </div>
    <p v-else-if="!listError && !processes.length">No hay fermentaciones que coincidan con los filtros.</p>
    <p v-if="listError" role="alert">{{ listError }}</p>
    <section v-if="busy" class="summary"><LoadingSkeleton layout="metric" /><LoadingSkeleton layout="text" /></section>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="!selected">Selecciona un proceso para consultar su evidencia.</p>
    <template v-if="process">
      <section class="summary" aria-label="Proceso seleccionado">
        <h2>{{ process.codigo_cuba }} · proceso #{{ process.id }}</h2>
        <p>Estado actual: {{ estados[process.estado] || process.estado }} · Inicio: {{ date(process.fecha_inicio) }} · {{ process.fecha_real_fin ? `Cierre: ${date(process.fecha_real_fin)}` : 'En curso' }}</p>
        <p>Perfil: {{ process.perfil_nombre || 'Sin perfil registrado' }} <span v-if="process.volumen_litros != null">· Volumen: {{ process.volumen_litros }} L</span></p>
        <p v-if="process.brix_final != null">°Brix al cierre: {{ process.brix_final }}</p>
        <p v-if="process.motivo_cierre">Observaciones de cierre: {{ process.motivo_cierre }}</p>
        <RouterLink :to="{ path: '/bitacora', query: { proceso: process.id } }">Bitácora de la fermentación</RouterLink>
        <RouterLink :to="`/cubas/${process.cuba_id}`">Ver estado actual de la cuba</RouterLink>
      </section>
      <CurveComparisonPanel :key="`curves-${process.id}-${revision}`" :process-id="process.id" />
      <ManualMeasurementsPanel :key="`manual-${process.id}`" :process-id="process.id" />
      <InterventionsPanel :key="`actions-${process.id}`" :process-id="process.id" />
    </template>
  </main>
</template>

<style scoped>
.lista-procesos { max-width: 100%; min-width: 0; overflow-x: auto; }
.lista-procesos table { width: 100%; border-collapse: collapse; font-size: .9rem; }
.lista-procesos caption { text-align: left; font-weight: 650; padding-bottom: .5rem; }
.lista-procesos td, .lista-procesos th { text-align: left; padding: .55rem; border-bottom: 1px solid var(--border-subtle); }
.lista-procesos .activo { font-weight: 700; color: var(--text-primary); }

.process-history { display: grid; gap: 1rem; color: var(--text-primary); }
.process-history h1 { font: 400 clamp(2.5rem, 4vw, 3.25rem)/1.08 var(--sidebar-display); color: #30232a; }
.controls:first-of-type { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 9rem), 1fr)); padding: 1rem; border: 1px solid #dbd2cc; border-radius: 12px; background: #fffdf9; }
.controls > label, .controls select { min-width: 0; }
.controls > label { grid-template-columns: minmax(0, 1fr); }
.controls { display: flex; flex-wrap: wrap; gap: 16px; align-items: end; }
label { display: grid; gap: 6px; font-size: .82rem; font-weight: 600; max-width: 100%; }
select, button { min-height: 2.5rem; padding: 6px 10px; background: #fffdf9; color: #30232a; border: 1px solid #8a7b85; border-radius: 6px; font: inherit; max-width: 100%; }
button:disabled { opacity: .55; cursor: default; }
button { background: #763c51; color: white; cursor: pointer; }
.summary a { display: inline-block; margin: .6rem 1rem 0 0; color: #763c51; text-decoration: underline; }
.lista-procesos th a { color: #763c51; text-decoration: underline; text-underline-offset: .2em; }
.summary { margin-top: 20px; padding: 20px; border: 1px solid #d8c8ce; border-radius: 12px; background: white; }
[role=alert] { color: #9a193f; } :focus-visible { outline: 3px solid #763c51; outline-offset: 3px; }
</style>
