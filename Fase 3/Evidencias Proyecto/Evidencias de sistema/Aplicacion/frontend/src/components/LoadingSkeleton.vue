<script setup>
defineProps({
  layout: { type: String, default: 'list' },
  rows: { type: Number, default: 3 },
  columns: { type: Number, default: 3 },
})
</script>

<template>
  <div class="loading-skeleton" :class="'sk-' + layout" role="status" aria-label="Cargando contenido"
    :style="{ '--sk-columns': columns }">
    <template v-if="layout === 'list' || layout === 'table'">
      <div v-for="row in rows" :key="row" class="sk-row" aria-hidden="true">
        <span class="sk-copy"><i></i><i></i></span>
        <i v-for="cell in (layout === 'table' ? columns - 1 : 1)" :key="cell"></i>
      </div>
    </template>
    <template v-else-if="layout === 'form'">
      <span v-for="field in rows" :key="field" class="sk-field" aria-hidden="true"><i></i><i></i></span>
    </template>
    <template v-else-if="layout === 'metric' || layout === 'text'">
      <i aria-hidden="true"></i><i aria-hidden="true"></i><i aria-hidden="true"></i>
    </template>
    <i v-else aria-hidden="true"></i>
  </div>
</template>

<style scoped>
.loading-skeleton { min-width: 0; max-width: 100%; }
.loading-skeleton i { display: block; width: 100%; height: .65rem; border-radius: .22rem; background: currentColor; opacity: .15; }
@media (prefers-reduced-motion: no-preference) {
  .loading-skeleton i { animation: sk-pulse 1.6s ease-in-out infinite alternate; }
}
@keyframes sk-pulse { to { opacity: .08; } }
.sk-row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, .35fr); align-items: center; gap: 1rem; padding-block: .85rem; }
.sk-row + .sk-row { border-top: 1px solid color-mix(in srgb, currentColor 12%, transparent); }
.sk-table .sk-row { grid-template-columns: repeat(var(--sk-columns), minmax(0, 1fr)); }
.sk-copy, .sk-field, .sk-text, .sk-metric { display: grid; gap: .5rem; }
.sk-copy i:first-child, .sk-text i:first-child { width: 62%; }
.sk-copy i:last-child, .sk-text i:last-child { width: 82%; }
.sk-row > i { width: 65%; }
.sk-metric { padding-block: .35rem; }
.sk-metric i:first-child { width: 72%; }
.sk-metric i:nth-child(2), .sk-value i { width: min(6rem, 70%); height: 2.25rem; }
.sk-metric i:last-child { width: 85%; }
.sk-control i, .sk-field i:last-child { height: 2.35rem; border-radius: .4rem; }
.sk-form { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(11rem,100%),1fr)); gap: 1rem; }
.sk-field i:first-child { width: 45%; }
.sk-chart { height: 100%; min-height: 8rem; display: grid; align-items: stretch; padding: .75rem; }
.sk-chart i { height: 100%; border-radius: 0; background: repeating-linear-gradient(to top,currentColor 0 1px,transparent 1px 25%); border-inline-start: 1px solid currentColor; }
</style>
