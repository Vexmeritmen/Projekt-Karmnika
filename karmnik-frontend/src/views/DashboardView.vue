<template>
  <h2>Panel</h2>

  <Message v-for="f in lowFoods" :key="f.id" severity="warn" style="margin-bottom: 0.5rem">
    Niski poziom karmy: <b>{{ f.name }}</b> ({{ f.level }} g). Uzupełnij karmnik.
  </Message>

  <div class="grid" style="margin: 1rem 0">
    <Card>
      <template #title>Wizyty dzisiaj</template>
      <template #content><div class="big">{{ todayCount }}</div></template>
    </Card>
    <Card>
      <template #title>Najczęstszy gatunek</template>
      <template #content><div class="big" style="font-size: 1.4rem">{{ topSpecies }}</div></template>
    </Card>
    <Card>
      <template #title>Wydane porcje dzisiaj</template>
      <template #content><div class="big">{{ dispensedToday }}</div></template>
    </Card>
  </div>

  <div class="grid">
    <Card>
      <template #title>Stan karmy</template>
      <template #content>
        <FoodLevel v-for="f in foods" :key="f.id" :food="f" />
      </template>
    </Card>
    <Card>
      <template #title>Ostatnie wizyty</template>
      <template #content>
        <DataTable :value="visits.slice(0, 6)" size="small">
          <Column header="Czas">
            <template #body="{ data }">{{ formatTime(data.observed_at) }}</template>
          </Column>
          <Column field="polish_name" header="Gatunek" />
          <Column field="source" header="Źródło" />
          <Column header="Karma">
            <template #body="{ data }">
              <i v-if="data.dispensed" class="pi pi-check" style="color: green"></i>
              <i v-else class="pi pi-times" style="color: gray"></i>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import Card from 'primevue/card'
import Message from 'primevue/message'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import FoodLevel from '../components/FoodLevel.vue'
import { getFoods, getVisits, formatTime, isToday } from '../api'

const foods = ref([])
const visits = ref([])
let timer = null

async function refresh() {
  foods.value = await getFoods()
  visits.value = await getVisits(2000)
}

onMounted(() => {
  refresh()
  timer = setInterval(refresh, 10000)
})

onUnmounted(() => {
  clearInterval(timer)
})

const lowFoods = computed(() => {
  return foods.value.filter((f) => f.level <= f.min_level)
})

const todayCount = computed(() => {
  return visits.value.filter((v) => isToday(v.observed_at)).length
})

const dispensedToday = computed(() => {
  return visits.value.filter((v) => v.dispensed && isToday(v.observed_at)).length
})

const topSpecies = computed(() => {
  const counts = {}
  for (const v of visits.value) {
    if (v.bird_detected) {
      counts[v.polish_name] = (counts[v.polish_name] || 0) + 1
    }
  }

  let best = '-'
  let bestCount = 0
  for (const name in counts) {
    if (counts[name] > bestCount) {
      best = name
      bestCount = counts[name]
    }
  }
  return best
})
</script>
