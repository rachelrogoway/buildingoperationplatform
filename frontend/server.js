// Custom Next.js server that proxies WebSocket connections to the backend.
// This lets external visitors (ngrok, tunnels) receive live events through
// the same host/port as the frontend — no need to expose port 8000 separately.
const { createServer } = require("http");
const { parse } = require("url");
const next = require("next");
const httpProxy = require("http-proxy");

const dev = process.env.NODE_ENV !== "production";
const app = next({ dev });
const handle = app.getRequestHandler();

const BACKEND_URL = process.env.BACKEND_URL || "http://localhost:8000";
const WS_BACKEND = BACKEND_URL.replace(/^http/, "ws");

app.prepare().then(() => {
  const proxy = httpProxy.createProxyServer({ ws: true });

  proxy.on("error", (err, req, res) => {
    console.error("[proxy error]", err.message);
    if (res && res.writeHead) {
      res.writeHead(502);
      res.end("Bad gateway");
    }
  });

  const server = createServer((req, res) => {
    const parsedUrl = parse(req.url, true);
    handle(req, res, parsedUrl);
  });

  // Proxy WebSocket upgrades to the backend
  server.on("upgrade", (req, socket, head) => {
    console.log("[WS proxy]", req.url, "→", WS_BACKEND);
    proxy.ws(req, socket, head, { target: WS_BACKEND });
  });

  server.listen(3000, () => {
    console.log(`> Ready on http://localhost:3000 (WebSocket proxy → ${WS_BACKEND})`);
  });
});
