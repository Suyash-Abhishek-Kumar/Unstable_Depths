import { defineConfig } from 'vite'

// itch.io serves the game from a folder it chooses, so every address must be relative.
export default defineConfig({ base: './' })
