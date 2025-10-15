// frontend/vite.config.js

import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Forces binding to the IPv4 address to avoid localhost issues
    host: '127.0.0.1', 
    // Uses port 3000, which showed the blank page (meaning it was reachable)
    port: 3000, 
  },
})