import { defineConfig } from 'vite'

const proxy = {
  '/api': {
    target: process.env.COMMONPLACE_API_TARGET || 'http://127.0.0.1:8000',
    rewrite: (path) => path.replace(/^\/api/, ''),
  },
}

export default defineConfig({
  esbuild: { jsx: 'automatic' },
  server: { proxy },
  preview: { proxy },
})
