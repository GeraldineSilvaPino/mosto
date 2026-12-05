<script setup>
defineProps({ layout: { type: String, default: 'rows' } })
</script>

<template>
  <div class="loading-skeleton" :class="{ cards: layout === 'cards' }" role="status" aria-label="Cargando contenido">
    <i aria-hidden="true"></i><i aria-hidden="true"></i><i aria-hidden="true"></i>
  </div>
</template>

<style scoped>
.loading-skeleton { display: grid; width: 100%; min-width: 0; gap: .65rem; padding: 1rem 0; grid-column: 1 / -1; }
i { display: block; height: .75rem; width: 84%; border-radius: .25rem; background: var(--line, #ded6ce); animation: pulse 1.6s ease-in-out infinite alternate; }
i:first-child { width: 42%; }
i:last-child { width: 66%; }
.cards { grid-template-columns: repeat(auto-fit, minmax(min(12rem, 100%), 1fr)); }
.cards i { width: 100%; height: 6rem; border-radius: .5rem; }
@keyframes pulse { to { opacity: .45; } }
@media (prefers-reduced-motion: reduce) { i { animation: none; } }
</style>
