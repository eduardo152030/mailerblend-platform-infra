import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";
import path from "path";
import { componentTagger } from "lovable-tagger";

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => ({
  preview: { headers: { "Content-Security-Policy": "connect-src 'self'" } },
  server: {
    headers: { "Content-Security-Policy": "connect-src 'self'" },
    host: "::",
    port: 8080,
    hmr: {
      overlay: false,
    },
  },
  plugins: [react(), mode === "development" && componentTagger(), process.env.VITE_CRM_UI_RUNTIME_AUTH === "1" && {
    name: "ct637-public-auth",
    transformIndexHtml: () => [{ tag: "script", attrs: { src: "/qa-public-auth.js" }, injectTo: "head-prepend" as const }],
  }].filter(Boolean),
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
}));
