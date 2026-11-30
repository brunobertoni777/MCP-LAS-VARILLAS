import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Backoffice en 5174 (CLAUDE.md). strictPort evita arrancar en otro puerto
// sin avisar, porque el backend solo permite 5173 y 5174 por CORS.
// El alias @compartido reutiliza frontend/src sin copiar dividirTexto.js.
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@compartido": fileURLToPath(new URL("../frontend/src", import.meta.url)),
    },
  },
  server: {
    port: 5174,
    strictPort: true,
    fs: {
      allow: [".."],
    },
  },
});
