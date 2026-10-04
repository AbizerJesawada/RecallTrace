import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { copyFile } from "node:fs/promises";
import { resolve } from "node:path";

export default defineConfig({
  base: "./",
  plugins: [
    react(),
    {
      name: "showcase-index",
      async closeBundle() {
        await copyFile(resolve(import.meta.dirname, "dist-showcase/showcase.html"), resolve(import.meta.dirname, "dist-showcase/index.html"));
      },
    },
  ],
  build: {
    outDir: "dist-showcase",
    rolldownOptions: { input: resolve(import.meta.dirname, "showcase.html") },
  },
});
