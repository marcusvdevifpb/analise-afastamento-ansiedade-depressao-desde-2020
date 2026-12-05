import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// base relativa: o build em dist/ funciona offline e em qualquer subpasta
export default defineConfig({
  base: './',
  plugins: [react()],
})
