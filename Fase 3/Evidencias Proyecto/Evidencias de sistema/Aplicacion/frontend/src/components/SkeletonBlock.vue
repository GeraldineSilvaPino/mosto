<script setup>
defineProps({
  width: { type: String, default: '100%' },
  height: { type: String, default: '.8rem' }
})
</script>

<template>
  <span class="skeleton-block" aria-hidden="true" :style="{ width, height }" />
</template>

<style scoped>
.skeleton-block { box-sizing:border-box; display:block; max-width:100%; border-radius:.3rem; background:#e5ded7; }
@media (prefers-reduced-motion:no-preference) {
  .skeleton-block { animation:archive-pulse 1.6s ease-in-out infinite alternate; }
}
@keyframes archive-pulse { to { opacity:.6; } }
</style>
