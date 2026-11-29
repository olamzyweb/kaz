module.exports = async ({ send, sleep, evalJs, fs }) => {
  await sleep(2000);
  for (const [pct, label] of [[55, "charging-mid"], [8, "charging-low"]]) {
    await evalJs(`renderBatt({percent: ${pct}, charging: true})`);
    await sleep(300);
    const r = await send("Page.captureScreenshot", { format: "png", clip: { x: 0, y: 0, width: 390, height: 40, scale: 3 } });
    fs.writeFileSync(`/tmp/kaz-hud-shots/${label}.png`, Buffer.from(r.data, "base64"));
  }
};
