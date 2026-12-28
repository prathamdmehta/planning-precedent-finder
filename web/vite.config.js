import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    // The page asks for /precedents, and Vite passes that on to FastAPI.
    // The browser sees one address, so no CORS setup is needed.
    proxy: { "/precedents": "http://127.0.0.1:8000" },
  },
});
