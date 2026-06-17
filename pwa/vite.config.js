import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

const base = process.env.VITE_BASE_PATH || "/projects/gyokan/";

export default defineConfig({
  base,
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["sql-wasm.wasm"],
      manifest: {
        name: "Parallel Reader",
        short_name: "ParallelR",
        description: "JP⇄EN parallel reading companion",
        theme_color: "#1a1a2e",
        background_color: "#1a1a2e",
        display: "standalone",
        start_url: base,
        icons: [
          { src: `${base}icon-192.png`, sizes: "192x192", type: "image/png" },
          { src: `${base}icon-512.png`, sizes: "512x512", type: "image/png" }
        ]
      },
      workbox: {
        // app shell + wasm cached; bundles live in OPFS, /ask is network-only
        globPatterns: ["**/*.{js,css,html,wasm,png}"],
        navigateFallback: "index.html"
      }
    })
  ],
  test: {
    environment: "jsdom",
    setupFiles: ["tests/setup.js"],
    globals: true
  }
});
