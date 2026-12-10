# Panel karmnika (Vue 3 + PrimeVue)

Panel pobiera wszystkie dane z backendu przez `/api`. Vite przekierowuje te zapytania na port 8000
(`vite.config.js`).

```
npm install
npm run dev
```

Panel działa na http://localhost:5173, a backend musi działać na porcie 8000.

Widoki są w `src/views/`: Panel, Kamera, Rozpoznawanie, Karma, Statystyki.
Wszystkie zapytania do backendu są w `src/api.js`.
