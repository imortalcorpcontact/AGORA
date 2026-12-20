import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({\n  plugins: [react()],\n  server: {\n    proxy: {\n      "/api": {\n        target: "http://127.0.0.1:8000",\n        changeOrigin: true,\n      },\n    },\n  },\n});
