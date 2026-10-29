
import { createApp } from 'vue'
import { createI18n } from 'vue-i18n'
import uiPlugin from '@nuxt/ui/vue-plugin'
import { addCollection } from '@iconify/vue'
import lucide from '@iconify-json/lucide/icons.json'
import coach from '../../frontend/i18n/locales/fr/coach.json'
import './main.css'
import App from './App.vue'
addCollection(lucide as any)
const i18n = createI18n({ legacy: false, locale: 'fr', messages: { fr: coach } })
createApp(App).use(uiPlugin).use(i18n).mount('#app')
