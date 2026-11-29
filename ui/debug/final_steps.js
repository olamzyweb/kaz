module.exports = async ({ send, sleep, evalJs, fs }) => {
  await sleep(2500);
  console.log("STEP sub text:", await evalJs("document.getElementById('sub').textContent"));
  console.log("STEP dot class:", await evalJs("document.getElementById('dot').className"));
  console.log("STEP battery html present:", await evalJs("document.getElementById('batt').classList.contains('show')"));
  const r1 = await send("Page.captureScreenshot", { format: "png" }); fs.writeFileSync("/tmp/kaz-hud-shots/phone-final.png", Buffer.from(r1.data, "base64"));
  await evalJs("document.getElementById('link').click()");
  await sleep(300);
  console.log("STEP modal open:", await evalJs("document.getElementById('pairmodal').classList.contains('show')"));
  await evalJs("document.getElementById('pmgen').click()");
  await sleep(1200);
  const msg = await evalJs("document.getElementById('pmgenmsg').textContent");
  console.log("STEP generated:", msg);
  const r2 = await send("Page.captureScreenshot", { format: "png" }); fs.writeFileSync("/tmp/kaz-hud-shots/pairmodal.png", Buffer.from(r2.data, "base64"));
  console.log("CODE", (msg.match(/\d{6}/) || [])[0]);
};
