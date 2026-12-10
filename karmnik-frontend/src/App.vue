<template>
  <div class="layout">
    <aside class="sidebar">
      <h1>Karmnik</h1>
      <RouterLink to="/"><i class="pi pi-home"></i> Panel</RouterLink>
      <RouterLink to="/kamera"><i class="pi pi-video"></i> Kamera</RouterLink>
      <RouterLink to="/rozpoznawanie"><i class="pi pi-camera"></i> Rozpoznawanie</RouterLink>
      <RouterLink to="/karma"><i class="pi pi-box"></i> Karma</RouterLink>
      <RouterLink to="/statystyki"><i class="pi pi-chart-bar"></i> Statystyki</RouterLink>
    </aside>
    <main class="content">
      <RouterView />
    </main>
    <Toast />
  </div>
</template>

<script setup>
import Toast from 'primevue/toast'
</script>
