import { after } from "node:test";
import { createServer } from "vite";

// Один загрузчик TS и TSX на тестовый файл, без запуска HTTP-сервера.
export const vite = await createServer({
  configFile: false, appType: "custom", optimizeDeps: { noDiscovery: true },
  server: { middlewareMode: true, hmr: false, ws: false, watch: null },
});

after(() => vite.close());
