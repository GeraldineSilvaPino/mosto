import apiClient from './api.js'

export const masterService = {
  listarRoles() {
    return apiClient.get('/api/roles').then(res => res.data)
  },
  listarModelosDispositivo() {
    return apiClient.get('/api/modelos-dispositivo').then(res => res.data)
  },
  fichaBodega(id) {
    return apiClient.get('/api/bodegas/' + id).then(res => res.data)
  },
  crearBodega(datos) {
    return apiClient.post('/api/bodegas', datos).then(res => res.data)
  },
  editarBodega(id, datos) {
    return apiClient.put('/api/bodegas/' + id, datos).then(res => res.data)
  },
  listarBodegas() {
    return apiClient.get('/api/bodegas').then((res) => res.data)
  },
  /**
   * Obtiene el catálogo de cepas viníferas
   */
  listarCepas() {
    return apiClient.get('/api/cepas').then((res) => res.data)
  },

  /**
   * Obtiene los tipos de material para cubas
   */
  listarMateriales() {
    return apiClient.get('/api/materiales-cuba').then((res) => res.data)
  }
}

export default masterService

