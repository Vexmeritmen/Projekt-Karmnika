<template>
  <h2>Statystyki</h2>

  <div class="grid">
    <Card>
      <template #title>Wizyty według gatunku</template>
      <template #content>
        <Chart type="bar" :data="bySpecies" :options="barOptions" style="height: 300px" />
      </template>
    </Card>
    <Card>
      <template #title>Wizyty dziennie (7 dni)</template>
      <template #content>
        <Chart type="line" :data="byDay" :options="lineOptions" style="height: 300px" />
      </template>
    </Card>
  </div>

  <Card style="margin-top: 1rem">
    <template #title>Historia wizyt</template>
    <template #content>
      <DataTable :value="visits" paginator :rows="10" size="small">
        <Column field="observed_at" header="Czas" sortable>
          <template #body="{ data }">{{ formatTime(data.observed_at) }}</template>
        </Column>
        <Column field="polish_name" header="Gatunek" sortable />
        <Column field="source" header="Źródło" sortable />
        <Column field="confidence" header="Pewność" sortable>
          <template #body="{ data }">{{ Math.round(data.confidence * 100) }}%</template>
        </Column>
        <Column field="dispensed" header="Karma">
          <template #body="{ data }">
            <Tag v-if="data.dispensed" severity="success" value="wydano" />
            <Tag v-else severity="secondary" value="nie" />
          </template>
        </Column>
        <Column field="corrected_name" header="Poprawka" />
      </DataTable>
    </template>
  </Card>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import Card from 'primevue/card'
import Chart from 'primevue/chart'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Tag from 'primevue/tag'
import { getVisits, formatTime } from '../api'

const visits = ref([])

onMounted(async () => {
  visits.value = await getVisits(2000)
})

const bySpecies = computed(() => {
  const counts = {}
  for (const v of visits.value) {
    let name = v.polish_name
    if (v.corrected_name) {
      name = v.corrected_name
    }
    counts[name] = (counts[name] || 0) + 1
  }

  const names = Object.keys(counts)
  names.sort((a, b) => counts[b] - counts[a])

  const values = []
  for (const name of names) {
    values.push(counts[name])
  }

  return {
    labels: names,
    datasets: [{ label: 'Wizyty', data: values, backgroundColor: '#3d6b4a' }],
  }
})

const byDay = computed(() => {
  const labels = []
  const values = []

  for (let i = 6; i >= 0; i--) {
    const day = new Date()
    day.setDate(day.getDate() - i)

    let count = 0
    for (const v of visits.value) {
      if (new Date(v.observed_at).toDateString() === day.toDateString()) {
        count = count + 1
      }
    }

    labels.push(day.toLocaleDateString('pl-PL', { weekday: 'short', day: 'numeric' }))
    values.push(count)
  }

  return {
    labels: labels,
    datasets: [{ label: 'Wizyty', data: values, borderColor: '#3d6b4a', backgroundColor: 'rgba(61,107,74,0.15)', fill: true }],
  }
})

const barOptions = { maintainAspectRatio: false, indexAxis: 'y', plugins: { legend: { display: false } } }
const lineOptions = { maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } }
</script>
