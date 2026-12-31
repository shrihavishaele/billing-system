import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      // rolldown-vite sometimes fails to resolve bare `tslib` during prebundle.
      // Point directly at the ESM build.
      tslib: fileURLToPath(new URL('./node_modules/tslib/tslib.es6.js', import.meta.url)),
    },
  },
  optimizeDeps: {
    include: ['tslib'],
  },
})
