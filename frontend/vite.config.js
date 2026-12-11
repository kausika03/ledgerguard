import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/health': 'http://127.0.0.1:8000',
      '/purchase-orders': 'http://127.0.0.1:8000',
      '/sample-invoices': 'http://127.0.0.1:8000',
      '/erp': 'http://127.0.0.1:8000',
      '/reconcile': 'http://127.0.0.1:8000',
    },
  },
});
