import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import basicSsl from "@vitejs/plugin-basic-ssl";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const useHttps = process.env.VITE_HTTPS !== "false";
const proxyTarget = process.env.VITE_PROXY_TARGET || "http://localhost:8000";

const certPath = path.resolve(__dirname, "certs/cert.pem");
const keyPath = path.resolve(__dirname, "certs/key.pem");
const hasCustomCert = fs.existsSync(certPath) && fs.existsSync(keyPath);

const httpsConfig = useHttps
  ? hasCustomCert
    ? {
        key: fs.readFileSync(keyPath),
        cert: fs.readFileSync(certPath),
      }
    : true
  : false;

const apiProxy = {
  "/api": {
    target: proxyTarget,
    changeOrigin: true,
    rewrite: (p) => p.replace(/^\/api/, ""),
  },
};

export default defineConfig({
  plugins: [react(), ...(useHttps && !hasCustomCert ? [basicSsl()] : [])],
  server: {
    host: "0.0.0.0",
    port: 5173,
    https: httpsConfig,
    proxy: apiProxy,
  },
  preview: {
    host: "0.0.0.0",
    port: 5173,
    https: httpsConfig,
    proxy: apiProxy,
  },
});
