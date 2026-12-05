<script setup>
import { ref } from 'vue'
import { Plus, X } from 'lucide-vue-next'

defineProps({ title: String, modal: Boolean, busy: Boolean })
const dialog = ref(null)
function close() { dialog.value?.close() }
defineExpose({ close })
</script>

<template>
  <div v-if="modal" class="register-action">
    <button type="button" class="register-create" aria-haspopup="dialog" @click="dialog.showModal()">
      <Plus :size="15" aria-hidden="true" />{{ title }}
    </button>
    <dialog ref="dialog" :aria-label="title" @cancel="busy && $event.preventDefault()">
      <header>
        <h2>{{ title }}</h2>
        <button type="button" aria-label="Cerrar formulario" :disabled="busy" @click="close"><X :size="18" /></button>
      </header>
      <slot />
    </dialog>
  </div>
  <details v-else>
    <summary>{{ title }}</summary>
    <slot />
  </details>
</template>

<style scoped>
dialog {
  margin: auto;
  width: min(40rem, calc(100% - 2rem));
  max-height: calc(100dvh - 2rem);
  padding: clamp(1rem, 3vw, 1.6rem);
  overflow: auto;
  overscroll-behavior: contain;
  color: #30232a;
  background: #fffdf9;
  border: 1px solid #dbd2ca;
  border-radius: 12px;
}
dialog::backdrop { background: rgb(42 28 37 / .52); }
header { display: flex; justify-content: space-between; align-items: center; gap: 1rem; }
h2 { margin: 0; font: 400 2rem/1.1 var(--font-serif); }
.register-action { padding-bottom: 16px; }
</style>
