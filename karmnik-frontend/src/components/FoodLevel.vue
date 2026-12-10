<template>
  <div class="food">
    <div class="row" style="justify-content: space-between">
      <strong>{{ food.name }}</strong>
      <Tag v-if="food.level <= food.min_level" severity="danger" value="Niski stan" />
    </div>
    <ProgressBar :value="Math.round((food.level / food.capacity) * 100)" :showValue="false"
                 style="height: 10px; margin: 0.5rem 0" />
    <span class="muted">{{ food.level }} / {{ food.capacity }} g (próg: {{ food.min_level }} g)</span>
  </div>
</template>

<script setup>
import ProgressBar from 'primevue/progressbar'
import Tag from 'primevue/tag'

defineProps({ food: Object })
</script>

<style scoped>
.food { margin-bottom: 1rem; }
</style>
