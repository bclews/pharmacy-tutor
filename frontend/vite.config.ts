import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In Docker Compose the backend service is reachable at "backend:8000".
// For local (non-Docker) development, override via BACKEND_URL env var.
const backendTarget = process.env.BACKEND_URL || "http://backend:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "/api": {
        target: backendTarget,
        changeOrigin: true,
      },
    },
  },
});
