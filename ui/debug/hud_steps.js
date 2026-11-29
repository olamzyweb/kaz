// Dev-only: scripted HUD session (called by cdp.js). Writes screenshots to $OUT.
module.exports = async ({ send, sleep, evalJs, fs }) => {
  const OUT = process.env.OUT;
  const shot = async (name) => {
    const r = await send("Page.captureScreenshot", { format: "png", clip: { x: 0, y: 0, width: 560, height: 300, scale: 1 } });
    fs.writeFileSync(`${OUT}/${name}.png`, Buffer.from(r.data, "base64"));
  };
  const rect = (sel) => evalJs(`(()=>{const r=document.querySelector('${sel}').getBoundingClientRect();return JSON.stringify({x:r.left+r.width/2,y:r.top+r.height/2,w:r.width,h:r.height})})()`).then(JSON.parse);
  const move = (x, y) => send("Input.dispatchMouseEvent", { type: "mouseMoved", x, y });
  const click = async (x, y) => { await move(x, y); await send("Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", clickCount: 1 }); await send("Input.dispatchMouseEvent", { type: "mouseReleased", x, y, button: "left", clickCount: 1 }); };
  const key = (k, code) => send("Input.dispatchKeyEvent", { type: "keyDown", key: k, code: code || k, windowsVirtualKeyCode: k === "Enter" ? 13 : k === "Escape" ? 27 : 0 }).then(() => send("Input.dispatchKeyEvent", { type: "keyUp", key: k, code: code || k }));
  const state = () => evalJs(`JSON.stringify({state:pill.dataset.state,typing:pill.dataset.typing||null,ask:ask.classList.contains('show'),card:card.classList.contains('show')})`);
  await send("Emulation.setDefaultBackgroundColorOverride", { color: { r: 70, g: 70, b: 78, a: 1 } });
  const log = (...a) => console.log("STEP", ...a);

  await sleep(800); await shot("1-idle"); log("idle", await state());

  let p = await rect("#pill"); await move(p.x, p.y); await sleep(900); await shot("2-hover"); log("hover", await state());

  const kb = await rect("#typebtn"); await click(kb.x, kb.y); await sleep(900); await shot("3-typing-open"); log("typing open", await state());
  await send("Input.insertText", { text: "what is fedora" }); await sleep(200); await shot("4-typing-text");
  await key("Enter"); await sleep(900); log("after Enter", await state()); await shot("5-after-enter");

  // auto-close: open then leave it alone
  await evalJs('setState("idle","")'); await sleep(700);
  p = await rect("#pill"); await move(p.x, p.y); await sleep(700);
  const kb2 = await rect("#typebtn"); await click(kb2.x, kb2.y); await sleep(500); log("reopened", await state()); await shot("5b-reopened");
  await move(900, 280); await sleep(2600); log("after pointer left + 2.6s", await state());
  await sleep(9000); log("after 11.5s idle", await state()); await shot("6-after-idle-close");

  // Esc closes
  await evalJs('setState("idle","")'); await sleep(700);
  p = await rect("#pill"); await move(p.x, p.y); await sleep(700);
  const kb3 = await rect("#typebtn"); await click(kb3.x, kb3.y); await sleep(500);
  await key("Escape"); await sleep(600); log("after Esc", await state());
};
