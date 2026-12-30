import tailwind from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  base: "./",
  plugins: [react(), tailwind()],
  build: { outDir: "../site", emptyOutDir: false, chunkSizeWarningLimit: 1200 },
});
