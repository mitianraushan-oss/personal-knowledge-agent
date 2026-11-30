import { defineConfig } from "vitest/config";
import path from "node:path";

const nodeMajor = Number(process.versions.node.split(".")[0]);

export default defineConfig({
  esbuild: { jsx: "automatic" },
  test: {
    environment: "jsdom",
    setupFiles: ["./vitest.setup.ts"],
    globals: true,
    // Node 25+ ships an experimental global localStorage that shadows jsdom's implementation.
    poolOptions: { forks: { execArgv: nodeMajor >= 25 ? ["--no-experimental-webstorage"] : [] } }
  },
  resolve: { alias: { "@": path.resolve(__dirname, ".") } }
});
