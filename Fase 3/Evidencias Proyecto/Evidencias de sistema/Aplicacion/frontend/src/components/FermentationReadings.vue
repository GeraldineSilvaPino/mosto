<script setup>
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { Chart, registerables } from 'chart.js'
import { Download, Table2 } from 'lucide-vue-next'
import SkeletonBlock from './SkeletonBlock.vue'
import api from '../services/api'
Chart.register(...registerables)
const props = defineProps({ process: {type:Object, default:null} })
const variables = { temperatura:'Temperatura del mosto (°C)', brix_aparente:'Brix aparente (°Bx)', ph:'pH', densidad_sg:'Densidad relativa (SG)', ambiente:'Temperatura ambiente (°C)', densidad:'Densidad manual (g/mL)' }
const rows = shallowRef([]), busy = ref(true), error = ref('')
const variable = ref('temperatura'), desde = ref(''), hasta = ref(''), page = ref(0), expanded = ref(false)
const canvas = ref(null), controller = new AbortController()
let chart
const date = value => value ? new Date(value).toLocaleString('es-CL') : 'Sin fecha'
const number = new Intl.NumberFormat('es-CL', {maximumFractionDigits:5})
const fields = computed(() => Object.keys(variables).filter(key => rows.value.some(row => row[key] != null)))
const invalidRange = computed(() => desde.value && hasta.value && desde.value > hasta.value)
const filtered = computed(() => {
  if (invalidRange.value) return []
  if (!desde.value && !hasta.value) return rows.value
  const start = desde.value ? new Date(desde.value + 'T00:00:00').getTime() : -Infinity
  const end = hasta.value ? new Date(hasta.value + 'T00:00:00') : null
  if (end) end.setDate(end.getDate()+1)
  return rows.value.filter(r => r.time != null && r.time >= start && (!end || r.time < end.getTime()))
})
const size = 25
const last = computed(() => rows.value.findLast(r => r.fecha && r.origen !== 'manual')?.fecha)
watch([desde,hasta], () => { page.value = 0 })
function quality(row, key) {
  if (key === 'temperatura') return row.calidad_temperatura || row.calidad
  if (key === 'brix_aparente') return row.calidad_brix || row.calidad
  return row.calidad
}
async function load() {
  busy.value = true
  error.value = ''
  try {
    const signal = controller.signal
    const all = []
    let despues = 0, ultimo
    do {
      const {data} = await api.get('/api/procesos/' + props.process.id + '/archivo/lecturas', {signal, params:{despues,ultimo}})
      all.push(...data.items)
      ultimo = data.ultimo
      despues = data.siguiente
    } while (despues != null)
    let offset = 0
    while (true) {
      const {data} = await api.get('/api/mediciones-manuales', {signal, params:{fermentacion_id:props.process.id,limit:100,offset}})
      for (const m of data.items) all.push({
        id:'M'+m.id, fecha:m.observado_en, recibido:m.registrado_en, origen:'manual', metodo:m.metodo,
        instrumento:m.instrumento, calidad:m.anulacion ? 'anulada' : 'good', [m.variable]:m.valor
      })
      offset += data.items.length
      if (!data.items.length || offset >= data.total) break
    }
    for (const row of all) row.time = row.fecha ? Date.parse(row.fecha) : null
    rows.value = all.sort((a,b) => (a.time ?? -Infinity) - (b.time ?? -Infinity))
    variable.value = fields.value.includes('brix_aparente') ? 'brix_aparente' : fields.value[0]
  } catch (e) {
    if (!controller.signal.aborted) error.value = 'No se pudieron cargar las lecturas. ' + e.message
  } finally { busy.value = false }
}
const datasets = computed(() => {
  const groups = new Map(), key = variable.value
  for (const row of filtered.value) {
    if (row.time == null) continue
    const manual = row.origen === 'manual'
    if (manual && row[key] == null) continue
    const group = [row.origen,row.equipo,row.calibracion, row.metodo,row.instrumento].join('|')
    if (!groups.has(group)) groups.set(group, {
      label:[row.origen,row.equipo && 'Equipo '+row.equipo,row.metodo,row.instrumento].filter(Boolean).join(' · '),
      data:[],showLine:!manual,pointStyle:manual?'triangle':'circle',pointRadius:manual?5:1,
      pointHitRadius:6,borderWidth:2,borderColor:manual?'#21758a':'#763c51',backgroundColor:manual?'#21758a':'#763c51',spanGaps:false
    })
    const points = groups.get(group).data
    if (!manual && points.length && row.time - points.at(-1).x > 15*60000) points.push({x:row.time-1,y:null})
    points.push({x:row.time,y:row[key] != null && quality(row,key) === 'good' ? Number(row[key]) : null})
  }
  return [...groups.values()].filter(g => g.data.some(p => p.y != null))
})
const axisDate = new Intl.DateTimeFormat('es-CL',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})
watch([canvas,datasets], () => {
  chart?.destroy()
  if (!canvas.value || !datasets.value.length) return
  chart = new Chart(canvas.value,{type:'scatter',data:{datasets:datasets.value},options:{
    responsive:true,maintainAspectRatio:false,animation:false,
    scales:{x:{type:'linear',bounds:'data',grid:{display:false},ticks:{maxTicksLimit:5,callback:v=>axisDate.format(v)}},
      y:{grid:{color:'#e6dfd8'},ticks:{maxTicksLimit:6}}},
    plugins:{legend:{display:true,labels:{usePointStyle:true,boxWidth:9}},tooltip:{callbacks:{
      title:items=>date(items[0].parsed.x), label:item=>item.dataset.label+' · '+number.format(item.parsed.y)
    }}}
  }})
}, {flush:'post'})
function exportCsv() {
  const metadata = ['Cuba','Proceso','ID de lectura','Fecha UTC','Observación original UTC','Recepción UTC','Origen','Equipo','Calibración','Método','Instrumento','Calidad general','Calidad temperatura','Calidad Brix']
  const keys = fields.value
  const cell = value => {
    let s = String(value ?? '')
    if (typeof value === 'string' && /^[=+@\-\t\r]/.test(s)) s = "'" + s
    return '"' + s.replaceAll('"','""') + '"'
  }
  const lines = [[...metadata,...keys.map(k=>variables[k])], ...rows.value.map(r=>[
    props.process.codigo_cuba,props.process.id,r.id,r.fecha,r.observado,r.recibido,r.origen,r.equipo,r.calibracion,r.metodo,r.instrumento,
    r.calidad,r.calidad_temperatura,r.calidad_brix,...keys.map(k=>r[k] == null ? null : Number(r[k]))
  ])]
  const url = URL.createObjectURL(new Blob(['\uFEFF',lines.map(l=>l.map(cell).join(',')).join('\r\n')], {type:'text/csv;charset=utf-8'}))
  const link = document.createElement('a')
  link.href=url; link.download='fermentacion-'+props.process.id+'-lecturas.csv'; link.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
if (props.process) load()
onBeforeUnmount(()=>{ controller.abort(); chart?.destroy() })
</script>

<template>
  <section class="readings" :aria-busy="busy" aria-label="Evolución del proceso">
    <header><div><h2>Evolución del proceso</h2><p v-if="busy"><SkeletonBlock width="15rem" height="1rem" /></p><p v-else-if="last">Última lectura de sensor · {{ date(last) }}</p></div>
      <SkeletonBlock v-if="busy" width="15.5rem" height="2.75rem" />
      <button v-else-if="rows.length" @click="exportCsv"><Download :size="16"/> Descargar todas las lecturas (CSV)</button>
    </header>
    <template v-if="busy">
      <div class="tools" aria-hidden="true">
        <div v-for="field in ['Variable','Desde','Hasta']" :key="field" class="sk-filter">{{ field }}
          <SkeletonBlock :width="field === 'Variable' ? '13rem' : '9rem'" height="2.75rem" />
        </div>
      </div>
      <div class="plot sk-plot" role="status" aria-label="Cargando lecturas">
        <SkeletonBlock width="7rem" />
        <div class="sk-axis" aria-hidden="true"><div v-for="n in 5" :key="n"><SkeletonBlock width="1.4rem" height=".55rem" /><i /></div></div>
        <div class="sk-ticks" aria-hidden="true"><SkeletonBlock v-for="n in 4" :key="n" width="12%" height=".6rem" /></div>
      </div>
      <SkeletonBlock width="10rem" height="2.75rem" />
    </template>
    <p v-else-if="error" role="alert">{{ error }} <button @click="load">Reintentar</button></p>
    <p v-else-if="!rows.length">Sin lecturas registradas para esta fermentación.</p>
    <template v-else>
      <div class="tools">
        <label v-if="fields.length">Variable<select v-model="variable" aria-label="Variable"><option v-for="k in fields" :key="k" :value="k">{{ variables[k] }}</option></select></label>
        <label>Desde<input type="date" v-model="desde" :max="hasta || undefined"></label>
        <label>Hasta<input type="date" v-model="hasta" :min="desde || undefined"></label>
        <button v-if="desde || hasta" @click="desde=''; hasta=''">Ver proceso completo</button>
      </div>
      <p v-if="invalidRange" role="alert">La fecha inicial debe ser anterior o igual a la final.</p>
      <div v-else-if="datasets.length" class="plot"><canvas ref="canvas" role="img" :aria-label="variables[variable] + ' por fecha y hora. Datos disponibles en Ver lecturas.'"/></div>
      <p v-else class="empty">{{ filtered.length ? 'Sin valores válidos para graficar esta variable en el intervalo.' : 'Sin lecturas en las fechas seleccionadas.' }}</p>
      <button class="toggle" :aria-expanded="expanded" @click="expanded=!expanded"><Table2 :size="16" />{{ expanded ? 'Ocultar lecturas' : 'Ver lecturas' }} ({{ filtered.length }})</button>
      <div v-if="expanded && filtered.length">
        <div class="scroll" tabindex="0" aria-label="Lecturas del proceso"><table><thead><tr><th>Fecha y hora local</th><th v-for="k in fields" :key="k">{{ variables[k] }}</th><th>Origen</th></tr></thead>
          <tbody><tr v-for="r in filtered.slice(page*size,(page+1)*size)" :key="r.id"><td>{{ date(r.fecha) }}</td>
            <td v-for="k in fields" :key="k">{{ r[k] == null ? '—' : number.format(r[k]) }} <small v-if="r[k] != null && quality(r,k) !== 'good'">{{ quality(r,k) }}</small></td>
            <td>{{ [r.origen,r.metodo].filter(Boolean).join(' · ') }}</td></tr></tbody></table></div>
        <div v-if="filtered.length > size" class="pages"><button :disabled="!page" @click="page--">Anterior</button>
          <span>{{ page*size+1 }}–{{ Math.min((page+1)*size,filtered.length) }} de {{ filtered.length }}</span>
          <button :disabled="(page+1)*size >= filtered.length" @click="page++">Siguiente</button></div>
      </div>
    </template>
  </section>
</template>

<style scoped>
.readings { min-width:0; padding:clamp(1rem,2.4vw,2rem); border:1px solid #dbd2cc; border-radius:14px; background:#fffdf9; display:grid; grid-template-columns:minmax(0,1fr); gap:1.25rem; }
header,.tools,.pages { display:flex; align-items:center; flex-wrap:wrap; gap:1rem; }
header { justify-content:space-between; }
h2 { font:400 clamp(1.7rem,2.5vw,2.15rem)/1.1 var(--sidebar-display); margin:0; } p { margin:0; } header p { margin-top:.5rem; color:#695d61; }
button,input,select { font:inherit; min-height:2.75rem; box-sizing:border-box; background:#fffdf9; color:#30232a; border:1px solid #a49799; border-radius:7px; padding:.45rem .75rem; max-width:100%; }
button { display:inline-flex; gap:.5rem; justify-content:center; align-items:center; font-weight:600; cursor:pointer; color:#763c51; }
button:hover:enabled { background:#f3ece6; }button:disabled { opacity:.5; }
.tools { align-items:end; padding:1rem 0; border-block:1px solid #dbd2cc; }
.sk-plot { display:grid; grid-template-rows:auto 1fr auto; gap:.85rem; }
.sk-plot > span { justify-self:center; }
.sk-axis { display:flex; flex-direction:column; justify-content:space-between; }
.sk-axis > div,.sk-ticks { display:flex; align-items:center; gap:.7rem; }
.sk-axis i { flex:1; border-bottom:1px solid #e6dfd8; }
.sk-ticks { justify-content:space-between; margin-left:2rem; }
label,.sk-filter { display:grid; grid-template-columns:minmax(0,1fr); gap:.4rem; font-size:.84rem; min-width:0; }.plot { min-width:0; position:relative; height:clamp(16rem,34vh,26rem); }.toggle { justify-self:start; }
.scroll { max-width:100%; overflow:auto; }.pages { margin-top:1rem; justify-content:space-between; }
table { border-collapse:collapse; width:100%; font-size:.86rem; font-variant-numeric:tabular-nums; }
td,th { text-align:left; padding:.65rem; border-bottom:1px solid #dbd2cc; }th { background:#f3eee8; }.empty { padding:2rem 0; }
@media(max-width:600px) { .tools { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); }.tools .sk-filter:first-child,.tools label:first-child:has(select),.tools button { grid-column:1/-1; }input {width:100%;min-width:0;} }
</style>
