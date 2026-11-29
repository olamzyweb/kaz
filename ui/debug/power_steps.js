module.exports = async ({ send, sleep, evalJs, fs }) => {
  await send("Page.enable");
  send("Page.handleJavaScriptDialog", { accept: true });  // auto-confirm the "put KAZ to sleep?" prompt
  await sleep(2000);
  console.log("STEP initial power class:", await evalJs("document.getElementById('power').className"));
  await evalJs("document.getElementById('power').click()");
  await sleep(1500);
  console.log("STEP after sleep click:", await evalJs("document.getElementById('power').className"), "| sub:", await evalJs("document.getElementById('sub').textContent"));
  const r = await send("Page.captureScreenshot", { format: "png" }); fs.writeFileSync("/tmp/kaz-hud-shots/power1.png", Buffer.from(r.data, "base64"));
  await evalJs("document.getElementById('power').click()");   // wake again: no confirm needed when already asleep
  await sleep(1500);
  console.log("STEP after wake click:", await evalJs("document.getElementById('power').className"), "| sub:", await evalJs("document.getElementById('sub').textContent"));
};
