<script setup>
import { computed, ref } from 'vue'
import api from '../services/api'

const catalogos = {
  cepas: { nombre: 'Cepas', campos: [['nombre_variedad', 'Variedad', 100], ['tipo_uva', 'Tipo de uva', 50]] },
  materiales: { nombre: 'Materiales de cuba', campos: [['nombre', 'Material', 100]] },
  modelos: { nombre: 'Modelos de dispositivo', campos: [['modelo', 'Modelo', 100], ['marca', 'Marca', 100], ['version_hardware', 'Versión de hardware', 50], ['arquitectura', 'Arquitectura', 100]] },
  roles: { nombre: 'Roles', campos: [['codigo', 'Código de rol', 50], ['descripcion', 'Descripción', 200]] }
}
const dialogo = ref(null)
const tipo = ref('cepas')
const filas = ref([])
const id = ref('')
const datos = ref({})
const ocupado = ref(false)
const listo = ref(false)
const aviso = ref('')
const error = ref('')
const campos = computed(() => catalogos[tipo.value].campos)
const url = computed(() => '/api/plataforma/catalogos/' + tipo.value)
function etiqueta(fila) {
  if (tipo.value === 'modelos') return [fila.marca, fila.modelo, fila.version_hardware].filter(Boolean).join(' · ')
  return fila[campos.value[0][0]]
}
function seleccionar() {
  const fila = filas.value.find(item => item.id === id.value)
  datos.value = Object.fromEntries(campos.value.map(([campo]) => [campo, fila?.[campo] || '']))
  aviso.value = error.value = ''
}
async function cargar() {
  id.value = ''
  filas.value = []
  seleccionar()
  listo.value = false
  ocupado.value = true
  try {
    filas.value = (await api.get(url.value)).data
    listo.value = true
  } catch (err) { error.value = err.message }
  finally { ocupado.value = false }
}
function abrir() {
  dialogo.value.showModal()
  cargar()
}
async function guardar() {
  if (ocupado.value || !listo.value) return
  ocupado.value = true
  aviso.value = error.value = ''
  try {
    const payload = Object.fromEntries(campos.value.map(([campo]) => [campo, datos.value[campo]?.trim() || null]))
    const respuesta = id.value ? await api.put(url.value + '/' + id.value, payload) : await api.post(url.value, payload)
    const nueva = respuesta.data
    filas.value = [...filas.value.filter(fila => fila.id !== nueva.id), nueva]
    id.value = nueva.id
    seleccionar()
    aviso.value = 'Entrada guardada.'
  } catch (err) { error.value = err.message }
  finally { ocupado.value = false }
}
</script>

<template>
  <button type="button" @click="abrir">Gestionar catálogos</button>
  <dialog ref="dialogo" aria-labelledby="titulo-catalogos" @cancel="ocupado && $event.preventDefault()">
    <form @submit.prevent="guardar">
      <h2 id="titulo-catalogos">Catálogos de plataforma</h2>
      <label for="catalogo-tipo">Catálogo</label>
        <select id="catalogo-tipo" v-model="tipo" :disabled="ocupado" @change="cargar">
          <option v-for="(cat, clave) in catalogos" :key="clave" :value="clave">{{ cat.nombre }}</option>
        </select>
      <fieldset :disabled="ocupado || !listo">
        <label for="catalogo-entrada">Entrada</label>
          <select id="catalogo-entrada" v-model="id" @change="seleccionar">
            <option value="">Crear entrada</option>
            <option v-for="fila in filas" :key="fila.id" :value="fila.id">{{ etiqueta(fila) }}</option>
          </select>
        <label v-for="([campo, titulo, max], indice) in campos" :key="campo">{{ titulo }}
          <select v-if="campo === 'codigo' && !id" v-model="datos[campo]" required>
            <option value="" disabled>Seleccionar rol</option>
            <option v-for="rol in ['admin', 'enologo', 'operador', 'lector']" :key="rol">{{ rol }}</option>
          </select>
          <input v-else v-model="datos[campo]" :required="indice === 0" :maxlength="max" :readonly="campo === 'codigo' && !!id">
        </label>
      </fieldset>
      <p v-if="error" role="alert">{{ error }} <button v-if="!listo" type="button" @click="cargar">Reintentar</button></p>
      <LoadingSkeleton layout="line" v-if="ocupado" /><p v-else-if="aviso" role="status">{{ aviso }}</p>
      <footer>
        <button type="button" :disabled="ocupado" @click="dialogo.close()">Cerrar</button>
        <button class="principal" :disabled="ocupado || !listo">Guardar entrada</button>
      </footer>
    </form>
  </dialog>
</template>
<style scoped>
button, input, select { font: inherit; padding: .55rem .85rem; border: 1px solid #a18e98; border-radius: .4rem; background: white; }
button { cursor: pointer; }
.principal { background: #763c51; color: white; }
dialog { margin: auto; padding: 1.25rem; width: min(32rem,94vw); max-height: 92vh; overflow: auto; border: 1px solid #cabcc1; border-radius: .65rem; }
dialog::backdrop { background: rgb(35 26 30 / .45); }
h2 { font-size: 1.2rem; }
fieldset { border: 0; padding: 0; min-width: 0; }
label { display: grid; gap: .2rem; margin-top: .65rem; }
input, select { min-width: 0; }
footer { display: flex; gap: .6rem; justify-content: flex-end; margin-top: 1rem; }
[role=alert] { color: #922c3f; }
</style>
