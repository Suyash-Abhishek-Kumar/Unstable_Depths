import { defineConfig } from '@playwright/test'

const BUILT = 'node_modules/.browser-test'

export default defineConfig({
  testDir: 'e2e',
  fullyParallel: true,
  workers: 4,
  use: { actionTimeout: 5_000, baseURL: 'http://localhost:5198', viewport: { width: 1280, height: 720 } },
  webServer: { command: `npx vite build --outDir ${BUILT} && npx vite preview --outDir ${BUILT} --port 5198 --strictPort`, url: 'http://localhost:5198', reuseExistingServer: false },
})
