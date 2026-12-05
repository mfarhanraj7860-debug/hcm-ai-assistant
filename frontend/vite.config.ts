import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The JSON API is on 8000. Keep /api as a frontend-only prefix so direct
// browser navigation to /policies and the other React routes reaches Vite.
const apiTarget = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: apiTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
