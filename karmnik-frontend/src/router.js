import { createRouter, createWebHistory } from 'vue-router'
import DashboardView from './views/DashboardView.vue'
import CameraView from './views/CameraView.vue'
import DetectView from './views/DetectView.vue'
import FoodView from './views/FoodView.vue'
import StatsView from './views/StatsView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: DashboardView },
    { path: '/kamera', component: CameraView },
    { path: '/rozpoznawanie', component: DetectView },
    { path: '/karma', component: FoodView },
    { path: '/statystyki', component: StatsView },
  ],
})

export default router
