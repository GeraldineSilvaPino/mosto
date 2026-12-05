<script setup>
import { computed, ref } from 'vue'
import cubaService from '../services/cubaService'
import masterService from '../services/masterService'
import { usePermisos } from '../services/permisos'

const emit = defineEmits(['registrada'])
const { usuario, puede } = usePermisos()
const bodegas = computed(() => (usuario.value?.memberships || []).filter(m => puede('cubas', m.bodega_id)))
const dialogo = ref(null)
const datos = ref({})
const materiales = ref([])
const cargando = ref(false)
const guardando = ref(false)
const error = ref('')
const confirmacion = ref('')

async function cargarMateriales() {
  cargando.value = true
  error.value = ''
  try {
    materiales.value = await masterService.listarMateriales()
    if (!materiales.value.length) error.value = 'El catálogo de materiales está vacío.'
  } catch (err) {
    error.value = err.message
  } finally {
    cargando.value = false
  }
}

function abrir() {
  datos.value = { bodega_id: bodegas.value[0]?.bodega_id, material_id: '', estado_operativo: 'disponible' }
  materiales.value = []
  confirmacion.value = ''
  dialogo.value.showModal()
  cargarMateriales()
}

async function guardar() {
  if (guardando.value) return
  guardando.value = true
  error.value = ''
  try {
    const cuba = await cubaService.registrarCuba(datos.value)
    confirmacion.value = 'Cuba ' + cuba.codigo_cuba + ' registrada.'
    dialogo.value.close()
    emit('registrada', cuba)
  } catch (err) {
    error.value = err.message
  } finally {
    guardando.value = false
  }
}
</script>

<template>
  <template v-if="puede('cubas')">
    <span v-if="confirmacion" role="status">{{ confirmacion }}</span>
    <button class="secondary" type="button" @click="abrir">Registrar cuba</button>
    <dialog ref="dialogo" aria-labelledby="alta-cuba-titulo" @cancel="guardando && $event.preventDefault()">
      <form @submit.prevent="guardar">
        <h2 id="alta-cuba-titulo">Registrar cuba</h2>
        <fieldset :disabled="guardando">
          <label>Bodega<select v-model="datos.bodega_id" required>
            <option v-for="b in bodegas" :key="b.bodega_id" :value="b.bodega_id">{{ b.bodega_nombre }}</option>
          </select></label>
          <label>Código<input v-model.trim="datos.codigo_cuba" maxlength="50" required></label>
          <label>Capacidad (litros)<input v-model="datos.capacidad_lts" type="number" min="0.01" max="99999999.99" step="0.01" required></label>
          <label>Sector<input v-model.trim="datos.ubicacion_en_bodega" maxlength="50" required></label>
          <label>Material<LoadingSkeleton layout="control" v-if="cargando" /><select v-else v-model="datos.material_id" required>
            <option value="" disabled>Selecciona un material</option>
            <option v-for="m in materiales" :key="m.id" :value="m.id">{{ m.nombre }}</option>
          </select></label>
          <label>Fecha de instalación<input v-model="datos.fecha_instalacion" type="date" required></label>
          <label>Estado operativo<select v-model="datos.estado_operativo">
            <option value="disponible">Disponible</option><option value="en_uso">En uso</option>
            <option value="mantencion">En mantención</option><option value="fuera_servicio">Fuera de servicio</option>
          </select></label>
        </fieldset>
        <p v-if="error" role="alert">{{ error }}</p>
        <button v-if="error && !materiales.length" type="button" class="secondary" @click="cargarMateriales">Reintentar carga</button>
        <footer>
          <button class="secondary" type="button" :disabled="guardando" @click="dialogo.close()">Cancelar</button>
          <button class="primary" :disabled="guardando || cargando || !materiales.length">{{ guardando ? 'Guardando…' : 'Guardar cuba' }}</button>
        </footer>
      </form>
    </dialog>
  </template>
</template>

<style scoped>
dialog { margin: auto; width: min(32rem, 94vw); max-height: 90vh; overflow: auto; padding: 1.4rem; border: 1px solid var(--line); border-radius: 12px; color: var(--ink); background: var(--sheet); }
dialog::backdrop { background: rgba(35, 28, 30, .45); }
h2 { font: 2rem var(--atlas-display); margin-bottom: 1rem; }
fieldset { border: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 11rem), 1fr)); gap: .8rem; }
label { display: grid; gap: .3rem; font-size: .85rem; }
input, select, button { font: inherit; }
input, select { width: 100%; min-width: 0; padding: .55rem; border: 1px solid var(--line); background: white; color: var(--ink); border-radius: 5px; }
button { padding: .6rem .9rem; border-radius: 7px; font-size: .85rem; }
.secondary { border: 1px solid var(--line); background: var(--sheet); color: var(--wine); }
.primary { background: var(--wine); color: white; }
button:disabled { opacity: .6; }
footer { margin-top: 1rem; display: flex; justify-content: flex-end; gap: .5rem; }
[role="alert"] { color: #8b263c; margin-top: .75rem; }
</style>
