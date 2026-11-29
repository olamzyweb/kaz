// Dev-only: tiny Chrome DevTools Protocol driver for the HUD test harness. Usage: node cdp.js <port> <script.js>
const port = process.argv[2], script = require("path").resolve(process.argv[3]);
(async () => {
  const pages = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
  const page = pages.find((p) => p.type === "page");
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 0; const pending = new Map();
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d.result ?? d.error); pending.delete(d.id); } };
  const send = (method, params = {}) => new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const evalJs = async (expr) => (await send("Runtime.evaluate", { expression: expr, returnByValue: true })).result?.value;
  await require(script)({ send, sleep, evalJs, fs: require("fs") });
  ws.close(); process.exit(0);
})().catch((e) => { console.error("CDP ERROR", e); process.exit(1); });
