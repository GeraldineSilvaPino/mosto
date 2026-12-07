import { onMounted, onBeforeUnmount, shallowRef } from 'vue'
import authService from './authService'

// Refleja las políticas de escritura de business_db. La API verifica cada petición.
const roles = {
  operacion: ['admin', 'enologo', 'operador'],
  cubas: ['admin', 'operador'],
  dispositivos: ['admin', 'operador'],
  perfiles: ['admin', 'enologo']
}

export function usePermisos() {
  const usuario = shallowRef(authService.obtenerUsuarioSesion())
  const actualizar = event => { usuario.value = event.detail }
  onMounted(() => window.addEventListener('mosto:user-updated', actualizar))
  onBeforeUnmount(() => window.removeEventListener('mosto:user-updated', actualizar))
  function puede(accion, bodegaId) {
    return usuario.value?.memberships?.some(m => roles[accion].includes(m.role) &&
      (bodegaId === undefined || m.bodega_id === bodegaId)) ?? false
  }
  return { usuario, puede }
}
