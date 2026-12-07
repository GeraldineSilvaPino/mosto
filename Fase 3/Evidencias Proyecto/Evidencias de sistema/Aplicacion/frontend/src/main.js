import { createApp } from 'vue'
import LoadingSkeleton from './components/LoadingSkeleton.vue'
import App from './App.vue'
import router from './router'
import './style.css'

const app = createApp(App)
app.component('LoadingSkeleton', LoadingSkeleton)
app.use(router)
app.mount('#app')
