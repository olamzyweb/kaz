// Dev-only: drive the phone page like a finger: drag the volume slider fast, then check copy buttons.
module.exports = async ({ send, sleep, evalJs, fs }) => {
  await sleep(2500);
  console.log("STEP vol strip visible:", await evalJs("document.getElementById('vol').classList.contains('show')"));
  for (let i = 0; i <= 40; i++) {      // a fast drag from 0 up to 80
    await evalJs(`(()=>{const s=document.getElementById('vslider');s.value=${i * 2};s.dispatchEvent(new Event('input'));})()`);
    await sleep(15);
  }
  await evalJs("document.getElementById('vslider').dispatchEvent(new Event('change'))");
  await sleep(2500);
  console.log("STEP slider shows:", await evalJs("document.getElementById('vslider').value"));
  // copy button: ask a typed question
  await evalJs("document.getElementById('t').value='what is two plus two'; document.getElementById('send').click()");
  await sleep(6000);
  console.log("STEP bubbles:", await evalJs("document.querySelectorAll('.msg').length"), "| copy buttons:", await evalJs("document.querySelectorAll('.cp').length"));
  console.log("STEP reply text:", await evalJs("document.querySelector('.msg:not(.me) .t').textContent"));
  await evalJs("document.querySelector('.cp').click()");
  await sleep(500);
  console.log("STEP after click button label:", await evalJs("document.querySelector('.cp').textContent"));
  const r = await send("Page.captureScreenshot", { format: "png" }); fs.writeFileSync("/tmp/kaz-hud-shots/phone5.png", Buffer.from(r.data, "base64"));
};
