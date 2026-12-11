import fs from "node:fs";
import path from "node:path";
import { getCertificate } from "@vitejs/plugin-basic-ssl";

const certsDir = path.resolve("certs");
const customCertPath = path.join(certsDir, "cert.pem");
const customKeyPath = path.join(certsDir, "key.pem");

let cert;
let key;
if (fs.existsSync(customCertPath) && fs.existsSync(customKeyPath)) {
  cert = fs.readFileSync(customCertPath, "utf8");
  key = fs.readFileSync(customKeyPath, "utf8");
} else {
  const combined = await getCertificate("node_modules/.vite/basic-ssl");
  const keyMatch = combined.match(/-----BEGIN [^-]*PRIVATE KEY-----[\s\S]*?-----END [^-]*PRIVATE KEY-----/);
  const certMatch = combined.match(/-----BEGIN CERTIFICATE-----[\s\S]*?-----END CERTIFICATE-----/);
  key = keyMatch?.[0] ?? combined;
  cert = certMatch?.[0] ?? combined;
}

const vitePort = 5174;
const proxyTarget = Deno.env.get("VITE_PROXY_TARGET") || "http://127.0.0.1:8000";

const viteProc = new Deno.Command("deno", {
  args: ["task", "dev", "--host", "127.0.0.1", "--port", String(vitePort), "--strictPort"],
  env: { ...Deno.env.toObject(), VITE_HTTPS: "false" },
  stdout: "inherit",
  stderr: "inherit",
}).spawn();

// Wait briefly for Vite internal HTTP server
for (let i = 0; i < 30; i++) {
  try {
    const res = await fetch(`http://127.0.0.1:${vitePort}/`);
    await res.body?.cancel();
    if (res.ok) break;
  } catch {
    await new Promise((r) => setTimeout(r, 300));
  }
}

console.log(`Green Vision AI HTTPS dev proxy listening on https://0.0.0.0:5173 -> Vite(:${vitePort}) & API(${proxyTarget})`);

Deno.serve({ hostname: "0.0.0.0", port: 5173, cert, key }, async (req) => {
  const url = new URL(req.url);
  const isApi = url.pathname.startsWith("/api");
  const upstreamBase = isApi ? proxyTarget : `http://127.0.0.1:${vitePort}`;
  const upstreamPath = isApi ? url.pathname.replace(/^\/api/, "") || "/" : url.pathname;
  const targetUrl = `${upstreamBase}${upstreamPath}${url.search}`;

  const headers = new Headers(req.headers);
  headers.delete("host");

  const upstreamRes = await fetch(targetUrl, {
    method: req.method,
    headers,
    body: req.method === "GET" || req.method === "HEAD" ? undefined : req.body,
  });

  return new Response(upstreamRes.body, {
    status: upstreamRes.status,
    statusText: upstreamRes.statusText,
    headers: upstreamRes.headers,
  });
});

const status = await viteProc.status;
Deno.exit(status.code);
