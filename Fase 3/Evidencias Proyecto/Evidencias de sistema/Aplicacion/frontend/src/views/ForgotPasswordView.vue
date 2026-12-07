<script setup>
import { ArrowRight } from 'lucide-vue-next'
import AuthLayout from '../layouts/AuthLayout.vue'
</script>

<template>
  <AuthLayout>
    <h1>Recuperar contraseña</h1>
    <p class="description">Contacta a quien administra tu bodega e indica el correo de tu cuenta. Tras verificar tu identidad, podrá asignarte una nueva contraseña desde Usuarios y roles.</p>
    <RouterLink class="submit" to="/login">Volver al inicio de sesión <ArrowRight :size="18" aria-hidden="true" /></RouterLink>
  </AuthLayout>
</template>

<style scoped src="../assets/auth-form.css"></style>
<style scoped>
.description { margin: 12px 0 30px; color: var(--muted); line-height: 1.6; }
a.submit { text-decoration: none; }
</style>
