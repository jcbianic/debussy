
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import ui from '@nuxt/ui/vite'
import { fileURLToPath } from 'node:url'
const fe = fileURLToPath(new URL('../frontend', import.meta.url))
export default defineConfig({
  resolve: { alias: { '~~': fe, '~': fe + '/app' } },
  server: { fs: { allow: ['/tmp/q10', '/media/jcbianic/FastData/jcbianic/Projets/inklyne/frontend/node_modules'] } },
  plugins: [
    vue(),
    ui({
      ui: { colors: { primary: 'nord-frost3', secondary: 'nord-frost3', success: 'nord-green', warning: 'nord-orange', error: 'nord-red', info: 'nord-frost3', neutral: 'slate' }, button: { slots: { base: 'font-mono' } } },
      autoImport: { imports: ['vue', 'vue-i18n'] },
      components: { dirs: ['../frontend/app/components/coach', 'src'] },
    }),
  ],
})
