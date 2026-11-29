// Dev-only: ask panel + reply card + auto states.
module.exports = async ({ send, sleep, evalJs, fs }) => {
  const OUT = process.env.OUT;
  const shot = async (name) => { const r = await send("Page.captureScreenshot", { format: "png", clip: { x: 0, y: 0, width: 560, height: 300, scale: 1 } }); fs.writeFileSync(`${OUT}/${name}.png`, Buffer.from(r.data, "base64")); };
  const rect = (sel) => evalJs(`(()=>{const r=document.querySelector('${sel}').getBoundingClientRect();return JSON.stringify({x:r.left+r.width/2,y:r.top+r.height/2})})()`).then(JSON.parse);
  const click = async (x, y) => { await send("Input.dispatchMouseEvent", { type: "mouseMoved", x, y }); await send("Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", clickCount: 1 }); await send("Input.dispatchMouseEvent", { type: "mouseReleased", x, y, button: "left", clickCount: 1 }); };
  const state = () => evalJs(`JSON.stringify({state:pill.dataset.state,typing:pill.dataset.typing||null,ask:ask.classList.contains('show'),card:card.classList.contains('show')})`);
  await send("Emulation.setDefaultBackgroundColorOverride", { color: { r: 70, g: 70, b: 78, a: 1 } });
  const log = (...a) => console.log("STEP", ...a);
  await sleep(600);
  // the harness injects a selection event through the real UI socket before this script runs (see hud_harness.py)
  await sleep(1200); await shot("7-ask-panel"); log("ask panel", await state());
  const b = await rect('#askbtns button[data-mode="explain"]'); await click(b.x, b.y); await sleep(900); log("after Explain click", await state()); await shot("8-after-explain");
  await sleep(2500); await shot("9-reply-card"); log("reply card", await state());
  const c = await rect("#card"); await click(c.x, c.y); await sleep(700); log("after clicking card", await state());
};
