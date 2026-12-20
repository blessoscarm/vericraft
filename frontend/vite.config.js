import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In development the browser calls /api which Vite proxies to the Flask
// backend (default http://localhost:5000). For production builds set
// VITE_API_BASE to your Render backend URL (e.g. https://vericraft-api.onrender.com)
// and the static bundle is deployed to Supabase Hosting.
//
// `preview` mirrors `dev` so a *built* app (`npm run preview`) can also reach
// the backend locally — without this, a production build has no /api proxy and
// every API call fails with a generic "Something went wrong".
const API_PROXY = {
  '/api': {
    target: process.env.VITE_API_TARGET || 'http://localhost:5000',
    changeOrigin: true,
  },
  '/uploads': {
    target: process.env.VITE_API_TARGET || 'http://localhost:5000',
    changeOrigin: true,
  },
}

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    // Accept the Arena live-preview host (and any other) so the dev server is reachable.
    allowedHosts: true,
    proxy: API_PROXY,
  },
  preview: {
    host: true,
    port: 4173,
    allowedHosts: true,
    proxy: API_PROXY,
  },
  build: {
    outDir: 'dist',
  },
})
