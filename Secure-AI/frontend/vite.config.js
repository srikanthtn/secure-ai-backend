import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { resolve } from 'path'

export default defineConfig({
  plugins: [react()],
  publicDir: 'public',
  server: {
    port: 5173,
    proxy: {
      '/api-discovery': {
        target: 'http://127.0.0.1:8090',
        changeOrigin: true,
        timeout: 30000,
        proxyTimeout: 30000,
        rewrite: (path) => path.replace(/^\/api-discovery/, '')
      },
      '/api': {
        target: 'http://127.0.0.1:8086',
        changeOrigin: true,
        timeout: 30000,
        proxyTimeout: 30000,
        rewrite: (path) => path.replace(/^\/api/, '')
      },
      '/ollama': {
        target: 'http://127.0.0.1:11434',
        changeOrigin: true,
        timeout: 8000,
        proxyTimeout: 8000,
        rewrite: (path) => path.replace(/^\/ollama/, '')
      },
      '/defense': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
        timeout: 5000,
        proxyTimeout: 5000,
        rewrite: (path) => path.replace(/^\/defense/, '')
      },
      '/giskard': {
        target: 'http://127.0.0.1:8091',
        changeOrigin: true,
        timeout: 60000,
        proxyTimeout: 60000,
        rewrite: (path) => path.replace(/^\/giskard/, '')
      }
    }
  }
})

