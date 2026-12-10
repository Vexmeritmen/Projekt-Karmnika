async function get(path) {
  const response = await fetch('/api' + path)
  return response.json()
}

async function send(method, path, body) {
  const response = await fetch('/api' + path, {
    method: method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  return response.json()
}

export function getFoods() {
  return get('/foods')
}

export function dispenseFood(foodId, grams) {
  return send('POST', '/foods/' + foodId + '/dispense', { grams: grams })
}

export function getSpecies() {
  return get('/species')
}

export function updateSpecies(latin, foodId, portion) {
  return send('PATCH', '/species/' + latin, { food_id: foodId, portion: portion })
}

export function getSettings() {
  return get('/settings')
}

export function updateSettings(settings) {
  return send('PUT', '/settings', settings)
}

export function getVisits(limit) {
  return get('/visits?limit=' + limit)
}

export function getCameraVisits() {
  return get('/visits?limit=100&source=kamera')
}

export async function detectBird(file) {
  const form = new FormData()
  form.append('file', file)
  const response = await fetch('/api/detect', { method: 'POST', body: form })
  return response.json()
}

export function correctVisit(id, latin) {
  return send('POST', '/visits/' + id + '/correction', { latin_name: latin })
}

export function getCameraStatus() {
  return get('/camera/status')
}

export async function getSpeciesOptions() {
  const species = await getSpecies()
  const options = []
  for (const s of species) {
    options.push({ label: s.polish_name + ' (' + s.latin_name + ')', value: s.latin_name })
  }
  options.push({ label: 'Inny obiekt / nie ptak', value: 'other' })
  return options
}

export function formatTime(text) {
  return new Date(text).toLocaleString('pl-PL')
}

export function isToday(text) {
  return new Date(text).toDateString() === new Date().toDateString()
}
