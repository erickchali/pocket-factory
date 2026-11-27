import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/tasks': 'http://localhost:8000' } }, // the tasks API (backend/)
  test: { environment: 'jsdom' },
})
