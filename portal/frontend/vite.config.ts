import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// Dev: Vite ở 5173, mọi /api chuyển sang Nest (PORTAL_API, mặc định localhost:3000) nên cookie cùng origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: process.env.PORTAL_API ?? 'http://localhost:3000', changeOrigin: false },
    },
  },
  build: { outDir: 'dist', sourcemap: false },
});
