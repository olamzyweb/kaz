// Dev-only: can a frameless always-on-top Electron window take keyboard focus on this desktop?
const { app, BrowserWindow } = require("electron");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const mk = (opts) => new BrowserWindow({ width: 300, height: 80, x: 700, y: 10, frame: false, transparent: true, show: false, alwaysOnTop: true, skipTaskbar: true,
  webPreferences: { sandbox: true }, ...opts });

async function variant(name, opts, act) {
  const w = mk(opts);
  try { await w.loadFile(require("path").join(__dirname, "blank.html")); } catch (e) { console.log("load error", e.message); }
  act.show(w);
  await sleep(500);
  act.focus(w);
  await sleep(800);
  const r = { name, winFocused: w.isFocused(), webFocused: w.webContents.isFocused() };
  w.webContents.executeJavaScript("document.hasFocus()").then((v) => (r.docHasFocus = v)).catch(() => {});
  await sleep(200);
  console.log("RESULT", JSON.stringify(r));
  w.destroy();
}

const V = {
  A: ["A: focusable:false -> setFocusable(true)+focus", { focusable: false }, { show: (w) => w.showInactive(), focus: (w) => { w.setFocusable(true); w.focus(); } }],
  B: ["B: focusable (default) + showInactive then focus()", {}, { show: (w) => w.showInactive(), focus: (w) => w.focus() }],
  C: ["C: type dock, focus()", { type: "dock" }, { show: (w) => w.showInactive(), focus: (w) => w.focus() }],
  D: ["D: normal show() then focus()", {}, { show: (w) => w.show(), focus: (w) => w.focus() }],
  E: ["E: focusable + shape + showInactive then focus()", {}, { show: (w) => { w.setShape([{x:0,y:0,width:300,height:80}]); w.showInactive(); }, focus: (w) => w.focus() }],
};
app.whenReady().then(async () => {
  const k = process.env.V || "A";
  await variant(...V[k]);
  app.quit();
});
