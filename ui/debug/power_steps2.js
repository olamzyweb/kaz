module.exports = async ({ send, sleep, evalJs, fs }) => {
  await sleep(2500);
  console.log("STEP loaded while asleep, power class:", await evalJs("document.getElementById('power').className"), "| sub:", await evalJs("document.getElementById('sub').textContent"));
  const r1 = await send("Page.captureScreenshot", { format: "png" }); fs.writeFileSync("/tmp/kaz-hud-shots/power-asleep.png", Buffer.from(r1.data, "base64"));
  await evalJs("document.getElementById('power').click()");  // already asleep: wakes without confirm()
  await sleep(2000);
  console.log("STEP after wake click, power class:", await evalJs("document.getElementById('power').className"), "| sub:", await evalJs("document.getElementById('sub').textContent"));
  const r2 = await send("Page.captureScreenshot", { format: "png" }); fs.writeFileSync("/tmp/kaz-hud-shots/power-awake.png", Buffer.from(r2.data, "base64"));
};
