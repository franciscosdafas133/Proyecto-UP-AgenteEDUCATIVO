import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  // Next deja jsx en "preserve". Vitest tiene que compilar el JSX para montar componentes.
  tsconfig: "./tsconfig.vitest.json",
  oxc: { jsx: { runtime: "automatic" } },
  test: { environment: "node" },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "."),
      "server-only": path.resolve(__dirname, "test/server-only.ts"),
    },
  },
});
