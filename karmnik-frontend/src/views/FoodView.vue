<template>
  <h2>Karma</h2>

  <div class="grid">
    <Card>
      <template #title>Stan karmy</template>
      <template #content>
        <FoodLevel v-for="f in foods" :key="f.id" :food="f" />
      </template>
    </Card>

    <Card>
      <template #title>Ręczne dozowanie</template>
      <template #content>
        <div class="row">
          <Select v-model="manualFood" :options="foods" optionLabel="name" optionValue="id" placeholder="Rodzaj karmy" />
          <InputNumber v-model="manualGrams" suffix=" g" :min="1" :max="500" style="width: 100px" />
          <Button label="Wydaj" icon="pi pi-send" @click="dispense" />
        </div>

        <h4>Ustawienia</h4>
        <div class="row">
          <label>Limit (min między porcjami dla gatunku):</label>
          <InputNumber v-model="settings.cooldown_minutes" :min="0" :max="1440" style="width: 80px" />
        </div>
        <div class="row" style="margin-top: 0.5rem">
          <label>Minimalna pewność rozpoznania:</label>
          <InputNumber v-model="settings.min_confidence" :min="0" :max="1" :step="0.05" :minFractionDigits="2"
                       showButtons style="width: 120px" />
        </div>
        <p class="muted" style="margin: 0.5rem 0 0">Limit 0 oznacza brak limitu.</p>
        <Button label="Zapisz ustawienia" severity="secondary" style="margin-top: 0.75rem" @click="saveSettings" />
      </template>
    </Card>
  </div>

  <Card style="margin-top: 1rem">
    <template #title>Przypisanie karmy do gatunków</template>
    <template #content>
      <DataTable :value="species" editMode="cell" @cell-edit-complete="onCellEdit" size="small" paginator :rows="15"
                 v-model:filters="filters" :globalFilterFields="['polish_name', 'latin_name']">
        <template #header>
          <InputText v-model="filters.global.value" placeholder="Szukaj gatunku" />
        </template>
        <Column field="polish_name" header="Gatunek">
          <template #body="{ data }">{{ data.polish_name }} <i class="muted">({{ data.latin_name }})</i></template>
        </Column>
        <Column field="food_id" header="Rodzaj karmy">
          <template #body="{ data }">{{ foodName(data.food_id) }}</template>
          <template #editor="{ data, field }">
            <Select v-model="data[field]" :options="foods" optionLabel="name" optionValue="id" showClear
                    placeholder="brak" />
          </template>
        </Column>
        <Column field="portion" header="Porcja [g]">
          <template #editor="{ data, field }">
            <InputNumber v-model="data[field]" :min="1" :max="100" />
          </template>
        </Column>
      </DataTable>
      <p class="muted">Kliknij komórkę, aby edytować.</p>
    </template>
  </Card>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import Card from 'primevue/card'
import Button from 'primevue/button'
import Select from 'primevue/select'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import { useToast } from 'primevue/usetoast'
import FoodLevel from '../components/FoodLevel.vue'
import { getFoods, getSpecies, getSettings, dispenseFood, updateSpecies, updateSettings } from '../api'

const toast = useToast()
const foods = ref([])
const species = ref([])
const settings = ref({})
const manualFood = ref(null)
const manualGrams = ref(10)
const filters = ref({ global: { value: null, matchMode: 'contains' } })

onMounted(async () => {
  foods.value = await getFoods()
  species.value = await getSpecies()
  settings.value = await getSettings()
})

function foodName(id) {
  for (const food of foods.value) {
    if (food.id === id) {
      return food.name
    }
  }
  return 'brak'
}

async function dispense() {
  const result = await dispenseFood(manualFood.value, manualGrams.value)
  if (result.detail) {
    toast.add({ severity: 'error', summary: 'Nie wydano', detail: result.detail, life: 4000 })
  } else {
    toast.add({ severity: 'success', summary: 'Wydano karmę', detail: manualGrams.value + ' g: ' + result.name, life: 2000 })
    foods.value = await getFoods()
  }
}

async function onCellEdit(event) {
  event.data[event.field] = event.newValue
  await updateSpecies(event.data.latin_name, event.data.food_id, event.data.portion)
}

async function saveSettings() {
  settings.value = await updateSettings(settings.value)
  toast.add({ severity: 'success', summary: 'Zapisano ustawienia', life: 2000 })
}
</script>
