module.exports = async ({ send, sleep, evalJs, fs }) => {
  await sleep(2000);
  await evalJs("document.getElementById('link').click()");
  await sleep(300);
  console.log("STEP modal open:", await evalJs("document.getElementById('pairmodal').classList.contains('show')"));
  await evalJs("document.getElementById('pmgen').click()");
  await sleep(1200);
  const msg = await evalJs("document.getElementById('pmgenmsg').textContent");
  console.log("STEP generated:", msg);
  const code = (msg.match(/\d{6}/) || [])[0];
  const r = await send("Page.captureScreenshot", { format: "png" }); fs.writeFileSync("/tmp/kaz-hud-shots/pairmodal.png", Buffer.from(r.data, "base64"));
  console.log("CODE", code);
};
