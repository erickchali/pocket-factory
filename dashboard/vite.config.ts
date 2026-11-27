import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // The page only ever talks to the factory server. It holds no keys.
  server: { proxy: { '/api': 'http://localhost:8100' } },
})
