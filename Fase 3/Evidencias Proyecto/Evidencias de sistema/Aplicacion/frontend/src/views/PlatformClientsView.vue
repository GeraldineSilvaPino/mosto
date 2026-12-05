<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '../services/api'
import CatalogosPlataforma from '../components/CatalogosPlataforma.vue'
import authService from '../services/authService'

const router = useRouter()
const clientes = ref([])
const cargando = ref(true)
const guardando = ref(false)
const error = ref('')
const errorFormulario = ref('')
const aviso = ref('')
const dialogo = ref(null)
const editarEstado = ref(null)
const datos = ref({})
const campos = [
  ['nombre', 'Nombre de empresa', 'text', 150], ['correo', 'Correo de contacto', 'email', 100],
  ['direccion', 'Dirección de empresa', 'text', 200], ['bodega', 'Primera bodega', 'text', 100],
  ['administrador', 'Nombre del administrador', 'text', 100], ['correo_administrador', 'Correo del administrador', 'email', 100],
  ['clave_inicial', 'Contraseña inicial', 'password', 256]
]

async function cargar() {
  cargando.value = true
  error.value = ''
  try { clientes.value = (await api.get('/api/plataforma/clientes')).data }
  catch (err) { error.value = err.message }
  finally { cargando.value = false }
}
onMounted(() => {
  window.addEventListener('mosto:auth-expired', salir)
  cargar()
})
onBeforeUnmount(() => window.removeEventListener('mosto:auth-expired', salir))

async function abrir(cliente = null) {
  editarEstado.value = cliente
  errorFormulario.value = aviso.value = ''
  datos.value = {}
  await nextTick()
  dialogo.value.showModal()
}
async function guardar() {
  if (guardando.value) return
  guardando.value = true
  errorFormulario.value = ''
  try {
    const cliente = editarEstado.value
    const { data } = cliente
      ? await api.patch('/api/plataforma/clientes/' + cliente.id + '/estado', { activo: !cliente.activo })
      : await api.post('/api/plataforma/clientes', datos.value)
    datos.value = {}
    dialogo.value.close()
    aviso.value = data.nombre + (data.activo ? ' está activa.' : ' está suspendida.')
    await cargar()
  } catch (err) { errorFormulario.value = err.message }
  finally { guardando.value = false }
}
function salir() { authService.cerrarSesion(); router.replace('/login') }
</script>

<template>
  <main class="clientes">
    <header><h1>Empresas cliente</h1><button type="button" @click="salir">Cerrar sesión</button></header>
    <div class="acciones">
      <button class="principal" type="button" @click="abrir()">Registrar empresa</button>
      <CatalogosPlataforma />
    </div>
    <p v-if="aviso" role="status">{{ aviso }}</p>
    <p v-if="error" role="alert">{{ error }} <button @click="cargar">Reintentar</button></p>
    <ul v-else-if="cargando" aria-label="Cargando empresas">
      <li v-for="n in 3" :key="n"><LoadingSkeleton class="client-name-placeholder" layout="text" /><LoadingSkeleton class="client-action-placeholder" layout="line" /><LoadingSkeleton class="client-action-placeholder" layout="control" /></li>
    </ul>
    <p v-else-if="!clientes.length">Aún no hay empresas registradas.</p>
    <ul v-else>
      <li v-for="c in clientes" :key="c.id">
        <div><h2>{{ c.nombre }}</h2><p>{{ c.correo }}<template v-if="c.correo && c.direccion"> · </template>{{ c.direccion }}</p></div>
        <strong>{{ c.activo ? 'Activa' : 'Suspendida' }}</strong>
        <button @click="abrir(c)">{{ c.activo ? 'Suspender' : 'Reactivar' }}</button>
      </li>
    </ul>
    <dialog ref="dialogo" aria-labelledby="operacion-cliente" @close="datos = {}" @cancel="guardando && $event.preventDefault()">
      <form @submit.prevent="guardar">
        <h2 id="operacion-cliente">{{ editarEstado ? (editarEstado.activo ? 'Suspender empresa' : 'Reactivar empresa') : 'Registrar empresa' }}</h2>
        <p v-if="editarEstado">{{ editarEstado.nombre }} · {{ editarEstado.activo ? 'Su personal perderá el acceso, incluidas las sesiones abiertas.' : 'Su personal activo recuperará el acceso a sus bodegas.' }}</p>
        <fieldset v-else :disabled="guardando">
          <label v-for="[key, label, tipo, max] in campos" :key="key">{{ label }}
            <input v-model="datos[key]" :type="tipo" required :maxlength="max" :minlength="tipo === 'password' ? 12 : 1" :autocomplete="tipo === 'password' ? 'new-password' : 'off'">
          </label>
        </fieldset>
        <p v-if="errorFormulario" role="alert">{{ errorFormulario }}</p>
        <footer>
          <button type="button" :disabled="guardando" @click="dialogo.close()">Cancelar</button>
          <button class="principal" :disabled="guardando">{{ guardando ? 'Guardando…' : 'Confirmar' }}</button>
        </footer>
      </form>
    </dialog>
  </main>
</template>

<style scoped>
.client-name-placeholder { width: min(55%, 22rem); }
.clientes li .client-action-placeholder { flex: 0 1 5rem; }
.clientes h1 { font: 400 clamp(2.5rem,4vw,3.25rem)/1.08 'Instrument Serif',Georgia,serif; }
.acciones { display: flex; flex-wrap: wrap; gap: .65rem; margin-bottom: 1.5rem; }
.clientes ul { background: #fffdf9; border: 1px solid #dbd2cc; border-radius: 12px; padding-inline: 1rem; }
.clientes li:last-child { border-bottom: 0; }
.clientes { max-width: 64rem; margin: 0 auto; padding: clamp(1rem,4vw,3rem); color: var(--text-primary); }
header, li, footer { display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; }
header { justify-content: space-between; margin-bottom: 1.5rem; }
ul { padding: 0; list-style: none; }
li { border-bottom: 1px solid #d8c8ce; padding: 1rem 0; }
li div { flex: 1 1 16rem; overflow-wrap: anywhere; }
h2 { font-size: 1.2rem; }
button, input { font: inherit; padding: .55rem .85rem; border: 1px solid #a18e98; border-radius: .4rem; background: white; }
button { cursor: pointer; }
.principal { background: #763c51; color: white; }
dialog { margin: auto; padding: 1.25rem; width: min(32rem,94vw); max-height: 92vh; overflow: auto; border: 1px solid #cabcc1; border-radius: .65rem; }
dialog::backdrop { background: rgb(35 26 30 / .45); }
fieldset { border: 0; padding: 0; }
label { display: grid; gap: .2rem; margin-top: .65rem; }
footer { margin-top: 1rem; justify-content: flex-end; }
[role=alert] { color: #922c3f; }
</style>
