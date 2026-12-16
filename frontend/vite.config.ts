/** Vite development-server configuration for the React client and FastAPI proxy. */
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In Docker the API is at http://api:8000; locally at http://localhost:8000.
/** Serve the app on its development port and forward API requests to the configured backend. */
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    allowedHosts: [".app.github.dev"],   // GitHub Codespaces forwarded-port URLs

    proxy: { "/api": process.env.API_URL ?? "http://localhost:8000" },
  },
});
