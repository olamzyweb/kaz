// Dev-only: verify Stop actually cancels a slow in-flight "thinking" request instead of only stopping audio.
module.exports = async ({ send, sleep, evalJs, fs }) => {
  await sleep(2500);
  await evalJs("document.getElementById('t').value='play Essence by Wizkid'; document.getElementById('kb').click();");
  await evalJs("document.getElementById('send').click()");
  await sleep(200);
  console.log("STEP state right after send:", await evalJs("document.body.dataset.s"));
  await evalJs("document.getElementById('stop').click()");
  await sleep(200);
  console.log("STEP state right after stop:", await evalJs("document.body.dataset.s"));
  console.log("STEP last bubble text:", await evalJs("document.querySelector('.msg:last-child .t').textContent"));
  await sleep(6000);   // the real backend call keeps running server-side; its late reply must NOT reopen the UI
  console.log("STEP state 6s later (must still be idle):", await evalJs("document.body.dataset.s"));
  console.log("STEP bubble count unchanged:", await evalJs("document.querySelectorAll('.msg').length"));
};
