import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import process from 'node:process'


export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: process.env.TEAMFLOW_API_URL || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/services': {
        target: process.env.TEAMFLOW_API_URL || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/static': {
        target: process.env.TEAMFLOW_API_URL || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
