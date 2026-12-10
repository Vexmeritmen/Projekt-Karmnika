<template>
  <h2>Kamera</h2>

  <div class="top-grid">
    <Card>
      <template #title>Podgląd na żywo</template>
      <template #content>
        <img v-if="status.preview" :src="liveUrl" class="live" alt="Obraz z kamery" />
        <div v-else class="placeholder">
          Podgląd nie jest skonfigurowany. Ustaw w terminalu backendu <code>TAPO_RTSP_URL</code>.
        </div>
      </template>
    </Card>

    <Card>
      <template #title>Monitor rozpoznawania</template>
      <template #content>
        <div class="stat"><span class="muted">Wizyty z kamery</span><b>{{ status.observations }}</b></div>
        <div class="stat"><span class="muted">Ostatnia wizyta</span><b>{{ lastVisit }}</b></div>
        <div class="stat"><span class="muted">Karma wydana dzisiaj</span><b>{{ fedToday }}</b></div>
        <p class="muted">Odświeżanie co 5 s</p>
      </template>
    </Card>
  </div>

  <h3>Wizyty</h3>
  <p v-if="visits.length == 0" class="muted">Na razie brak wizyt.</p>

  <div class="visits">
    <Card v-for="v in visits" :key="v.id">
      <template #header>
        <img :src="v.image_url" class="photo" alt="Zdjęcie ptaka" />
      </template>
      <template #title>{{ v.polish_name }}</template>
      <template #subtitle><i>{{ v.latin_name }}</i></template>
      <template #content>
        <div class="row" style="justify-content: space-between">
          <span>Pewność: <b>{{ Math.round(v.confidence * 100) }}%</b></span>
          <span class="muted">{{ formatTime(v.observed_at) }}</span>
        </div>
        <div :class="v.dispensed ? 'feed ok' : 'feed no'">{{ v.reason }}</div>
        <div class="muted small">Widziany w {{ v.frames }} klatkach</div>
        <div class="top">
          <div v-for="t in v.top5.slice(1, 3)" :key="t.latin_name" class="row" style="justify-content: space-between">
            <span>{{ t.polish_name }}</span><span>{{ Math.round(t.probability * 100) }}%</span>
          </div>
        </div>
        <div class="row fix">
          <Select v-model="corrections[v.id]" :options="speciesOptions" optionLabel="label" optionValue="value"
                  filter placeholder="Błędny gatunek? Popraw" style="flex: 1; min-width: 0" size="small" />
          <Button icon="pi pi-check" size="small" severity="secondary" @click="saveCorrection(v)" />
        </div>
        <p v-if="v.corrected_name" class="muted small">Poprawiono na: <b>{{ v.corrected_name }}</b></p>
      </template>
    </Card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import Card from 'primevue/card'
import Button from 'primevue/button'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import { getCameraStatus, getCameraVisits, getSpeciesOptions, correctVisit, formatTime, isToday } from '../api'

const toast = useToast()
const liveUrl = '/api/camera/live'
const status = ref({})
const visits = ref([])
const speciesOptions = ref([])
const corrections = ref({})
let timer = null

async function refresh() {
  status.value = await getCameraStatus()
  visits.value = await getCameraVisits()
}

async function saveCorrection(visit) {
  const updated = await correctVisit(visit.id, corrections.value[visit.id])
  visit.corrected_name = updated.corrected_name
  toast.add({ severity: 'success', summary: 'Zapisano poprawkę', detail: updated.corrected_name, life: 3000 })
}

const lastVisit = computed(() => {
  if (status.value.last) {
    return formatTime(status.value.last)
  }
  return '-'
})

const fedToday = computed(() => {
  return visits.value.filter((v) => v.dispensed && isToday(v.observed_at)).length
})

onMounted(async () => {
  refresh()
  speciesOptions.value = await getSpeciesOptions()
  timer = setInterval(refresh, 5000)
})

onUnmounted(() => {
  clearInterval(timer)
})
</script>

<style scoped>
.top-grid { display: grid; gap: 1rem; grid-template-columns: minmax(0, 2fr) minmax(220px, 1fr); }
.live { width: 100%; border-radius: 8px; background: #1f2a1f; display: block; }
.placeholder {
  aspect-ratio: 16 / 9; display: flex; align-items: center; justify-content: center; text-align: center;
  background: #eef1ee; border-radius: 8px; color: #6b776d; padding: 1rem;
}
.stat { display: flex; justify-content: space-between; padding: 0.4rem 0; border-bottom: 1px solid #eef1ee; }
.visits { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); }
.photo { width: 100%; height: 180px; object-fit: cover; border-radius: 12px 12px 0 0; display: block; }
.feed { margin-top: 0.5rem; font-size: 0.9rem; }
.ok { color: #1f7a3f; }
.no { color: #8a6d1f; }
.small { font-size: 0.85rem; margin: 0.3rem 0 0; }
.top { margin-top: 0.6rem; padding-top: 0.4rem; border-top: 1px solid #eef1ee; font-size: 0.85rem; color: #6b776d; }
.fix { margin-top: 0.7rem; flex-wrap: nowrap; gap: 0.4rem; }
code { background: #eef1ee; padding: 0 0.3rem; border-radius: 4px; }
</style>
