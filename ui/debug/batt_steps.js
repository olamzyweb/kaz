module.exports = async ({ send, sleep, evalJs, fs }) => {
  await sleep(2000);
  const shot = async (name) => { const r = await send("Page.captureScreenshot", { format: "png", clip: { x: 0, y: 0, width: 390, height: 40, scale: 2 } }); fs.writeFileSync(`/tmp/kaz-hud-shots/${name}.png`, Buffer.from(r.data, "base64")); };
  for (const [pct, charging, label] of [[55, false, "normal"], [20, false, "red-at-20"], [21, false, "ok-at-21"], [10, false, "blink-at-10"], [10, true, "charging-overrides-10"]]) {
    await evalJs(`renderBatt({percent: ${pct}, charging: ${charging}})`);
    await sleep(300);
    console.log(label, "-> class:", await evalJs("document.getElementById('batt').className"));
    await shot(label);
  }
};
