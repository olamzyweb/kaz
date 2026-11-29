"use strict";
// Synthesised UI sound effects (WebAudio) — no audio files, no extra processes.
const KazSounds = (() => {
  let ctx = null;
  const master = { gain: 0.16 };

  function ac() {
    if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
    if (ctx.state === "suspended") ctx.resume();
    return ctx;
  }

  // One soft tone with an attack/decay envelope and an optional pitch glide.
  function tone({ f0, f1 = f0, at = 0, dur = 0.12, type = "sine", vol = 1 }) {
    const c = ac();
    const t0 = c.currentTime + at;
    const osc = c.createOscillator();
    const g = c.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(f0, t0);
    osc.frequency.exponentialRampToValueAtTime(Math.max(f1, 1), t0 + dur);
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(master.gain * vol, t0 + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    osc.connect(g).connect(c.destination);
    osc.start(t0);
    osc.stop(t0 + dur + 0.02);
  }

  const bank = {
    // Power-up sweep with a shimmer on top
    startup: () => {
      tone({ f0: 220, f1: 880, dur: 0.38, type: "sawtooth", vol: 0.45 });
      tone({ f0: 440, f1: 1760, dur: 0.38, vol: 0.7 });
      tone({ f0: 1318, at: 0.34, dur: 0.22, vol: 0.6 });
    },
    // Two quick rising blips: "I'm listening"
    listen: () => {
      tone({ f0: 880, f1: 1175, dur: 0.09 });
      tone({ f0: 1175, f1: 1568, at: 0.08, dur: 0.12 });
    },
    transcribing: () => tone({ f0: 1000, f1: 1200, dur: 0.07, vol: 0.6 }),
    thinking: () => tone({ f0: 520, f1: 780, dur: 0.1, vol: 0.5 }),
    // Rising major third: "done"
    complete: () => {
      tone({ f0: 784, dur: 0.1 });
      tone({ f0: 988, at: 0.09, dur: 0.16 });
    },
    // Soft falling pair
    alert: () => {
      tone({ f0: 440, f1: 330, dur: 0.14, type: "triangle", vol: 1.2 });
      tone({ f0: 330, f1: 220, at: 0.13, dur: 0.2, type: "triangle", vol: 1.2 });
    },
  };

  return { play: (name) => { try { (bank[name] || (() => {}))(); } catch (_) {} } };
})();
