// Dev-only: capture the waveform at specific moments (levels are pushed by wave_test.py).
module.exports = async ({ send, sleep, evalJs, fs }) => {
  const OUT = process.env.OUT;
  await send("Emulation.setDefaultBackgroundColorOverride", { color: { r: 70, g: 70, b: 78, a: 1 } });
  const shot = async (name) => { const r = await send("Page.captureScreenshot", { format: "png", clip: { x: 130, y: 0, width: 300, height: 70, scale: 2 } }); fs.writeFileSync(`${OUT}/${name}.png`, Buffer.from(r.data, "base64")); };
  const bars = () => evalJs("JSON.stringify(hist.map(v=>Math.round(v*100)))");
  await sleep(1500);                         // wave_test.py starts pushing "speech" at t=0.5s
  await shot("w1-speech"); console.log("STEP speech bars   ", await bars());
  await sleep(3200);                         // wave_test.py sends silence from t=3.0s
  await shot("w2-silence"); console.log("STEP silence bars  ", await bars());
  console.log("STEP state", await evalJs("state"));
};
