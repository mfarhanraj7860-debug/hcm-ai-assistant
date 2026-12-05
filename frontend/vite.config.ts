import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The JSON API is on 8000. Port 8080 serves the existing HTML pages, including
// conflicting paths such as GET /policies, so it cannot proxy these API calls.
const apiTarget = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/me": apiTarget,
      "/chat/ask": apiTarget,
      "/credits/": apiTarget,
      "/company/": apiTarget,
      "/policies": apiTarget,
      "/dev/": apiTarget,
    },
  },
});
