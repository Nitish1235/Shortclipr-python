import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { landingDevRoutingPlugin } from './scripts/vite-landing-plugin.mjs'

export default defineConfig({
  plugins: [react(), landingDevRoutingPlugin()],
  server: {
    port: 4173,
    strictPort: true,
    proxy: {
      '/v1': 'http://127.0.0.1:8080',
      '/health': 'http://127.0.0.1:8080',
    },
  },
  // Do not publish source maps that expose implementation details.
  build: { sourcemap: false },
})
