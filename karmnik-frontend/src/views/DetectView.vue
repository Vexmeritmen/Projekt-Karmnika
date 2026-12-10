<template>
  <h2>Rozpoznawanie</h2>

  <Card>
    <template #title>Dodaj zdjęcia</template>
    <template #content>
      <input type="file" accept="image/*" multiple @change="onFiles" />

      <div class="thumbs">
        <img v-for="item in chosen" :key="item.preview" :src="item.preview" alt="" />
      </div>

      <Button label="Rozpoznaj" icon="pi pi-search" :loading="loading" style="margin-top: 1rem" @click="detectAll" />
    </template>
  </Card>

  <div class="results">
    <Card v-for="r in results" :key="r.id">
      <template #header>
        <div class="photo-wrap">
          <img :src="r.preview" alt="" />
          <div v-if="r.box" class="box" :style="boxStyle(r)"></div>
        </div>
      </template>
      <template #title>{{ r.polish_name }}</template>
      <template #subtitle><i>{{ r.latin_name }}</i></template>
      <template #content>
        <p v-if="r.bird_detected" class="muted" style="margin-top: 0">
          Pewność: <b>{{ Math.round(r.confidence * 100) }}%</b>
        </p>
        <Message :severity="r.dispensed ? 'success' : 'warn'">{{ r.reason }}</Message>

        <div class="top5">
          <div v-for="t in r.top5" :key="t.latin_name" class="top5-row">
            <span>{{ t.polish_name }}</span><span>{{ (t.probability * 100).toFixed(1) }}%</span>
          </div>
        </div>

        <div class="row" style="margin-top: 0.8rem">
          <Select v-model="r.correction" :options="speciesOptions" optionLabel="label" optionValue="value" filter
                  placeholder="Poprawny gatunek" style="flex: 1; min-width: 160px" />
          <Button icon="pi pi-check" severity="secondary" @click="saveCorrection(r)" />
        </div>
        <p v-if="r.corrected_name" class="muted">Poprawiono na: {{ r.corrected_name }}</p>
      </template>
    </Card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import Card from 'primevue/card'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'
import { detectBird, correctVisit, getSpeciesOptions } from '../api'

const toast = useToast()
const chosen = ref([])
const results = ref([])
const loading = ref(false)
const speciesOptions = ref([])

onMounted(async () => {
  speciesOptions.value = await getSpeciesOptions()
})

function onFiles(event) {
  chosen.value = []
  for (const file of event.target.files) {
    chosen.value.push({ file: file, preview: URL.createObjectURL(file) })
  }
}

async function detectAll() {
  loading.value = true
  for (const item of chosen.value) {
    const result = await detectBird(item.file)
    result.preview = item.preview
    result.correction = null
    results.value.unshift(result)
  }
  chosen.value = []
  loading.value = false
}

function boxStyle(r) {
  const width = r.image_size[0]
  const height = r.image_size[1]
  const x1 = r.box[0]
  const y1 = r.box[1]
  const x2 = r.box[2]
  const y2 = r.box[3]
  return {
    left: (x1 / width) * 100 + '%',
    top: (y1 / height) * 100 + '%',
    width: ((x2 - x1) / width) * 100 + '%',
    height: ((y2 - y1) / height) * 100 + '%',
  }
}

async function saveCorrection(r) {
  const updated = await correctVisit(r.id, r.correction)
  r.corrected_name = updated.corrected_name
  toast.add({ severity: 'success', summary: 'Zapisano poprawkę', detail: updated.corrected_name, life: 3000 })
}
</script>

<style scoped>
.thumbs { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 1rem; }
.thumbs img { width: 90px; height: 70px; object-fit: cover; border-radius: 6px; }
.results { display: grid; gap: 1rem; margin-top: 1rem; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); }
.photo-wrap { position: relative; }
.photo-wrap img { width: 100%; display: block; border-radius: 12px 12px 0 0; }
.box { position: absolute; border: 3px solid #22c55e; border-radius: 4px; }
.top5 { margin-top: 0.8rem; font-size: 0.9rem; }
.top5-row { display: flex; justify-content: space-between; padding: 0.15rem 0; border-bottom: 1px solid #eef1ee; }
</style>
