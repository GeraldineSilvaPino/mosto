import { onBeforeUnmount, onMounted, ref } from 'vue'

export function useRelojMonitor() {
  const ahora = ref(Date.now())
  let timer
  onMounted(() => { timer = setInterval(() => { ahora.value = Date.now() }, 1000) })
  onBeforeUnmount(() => clearInterval(timer))
  return ahora
}

export function lecturaVigente(cuba, ahora) {
  return ahora <= Date.parse(cuba?.lectura_vigente_hasta)
}
