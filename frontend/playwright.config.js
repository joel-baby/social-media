import { fileURLToPath } from 'node:url'
import { defineConfig } from '@playwright/test'

if (!process.env.DATABASE_URL || !process.env.JWT_SECRET) {
  throw new Error('Set DATABASE_URL to a migrated test database and configure JWT_SECRET.')
}

const apiUrl = 'http://127.0.0.1:8768'
const frontendUrl = 'http://127.0.0.1:8769'

export default defineConfig({
  testDir: './tests',
  use: {
    baseURL: frontendUrl,
    browserName: 'chromium',
  },
  webServer: [
    {
      command: 'uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8768',
      cwd: fileURLToPath(new URL('../backend/', import.meta.url)),
      url: `${apiUrl}/health`,
    },
    {
      command: 'node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 8769 --strictPort',
      env: { COMMONPLACE_API_TARGET: apiUrl },
      url: frontendUrl,
    },
  ],
})
