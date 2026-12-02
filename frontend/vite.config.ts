import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the browser calls /api/... and Vite forwards it to the FastAPI server.
// In Docker, nginx does the same forwarding (see nginx.conf), so the code is identical.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
