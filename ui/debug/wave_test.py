"""Dev-only: verify the HUD waveform follows real level events (and goes flat in silence)."""
import json, math, os, socket, subprocess, sys, threading, time
from pathlib import Path
UI = Path(__file__).resolve().parents[1]; OUT = Path("/tmp/kaz-hud-shots"); OUT.mkdir(exist_ok=True)
UI_SOCK, PORT = "/tmp/kaz-ui-test2.sock", "9334"
def push(evt):
    with socket.socket(socket.AF_UNIX) as s: s.connect(UI_SOCK); s.sendall((json.dumps(evt) + "\n").encode())
subprocess.run(["systemctl", "--user", "stop", "kaz-ui.service"]); time.sleep(1.5)
env = {**os.environ, "KAZ_UI_SOCK": UI_SOCK, "KAZ_AI_SOCK": "/tmp/none.sock"}
hud = subprocess.Popen([str(UI/"node_modules/.bin/electron"), ".", "--ozone-platform=x11", f"--remote-debugging-port={PORT}", "--user-data-dir=/tmp/kaz-hud-test2"],
                       cwd=UI, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(40):
        if os.path.exists(UI_SOCK): break
        time.sleep(0.3)
    time.sleep(2)
    push({"type": "state", "state": "listening", "text": "Listening..."})
    def feed():
        time.sleep(0.5); t0 = time.time()
        conn = socket.socket(socket.AF_UNIX); conn.connect(UI_SOCK)          # one connection, like the daemon's sender
        while time.time() - t0 < 2.5:                                         # ~2.5 s of speech-shaped loudness, 30 Hz
            t = time.time() - t0
            v = 0.15 + 0.8 * abs(math.sin(t * 5.0)) * (0.4 + 0.6 * abs(math.sin(t * 1.3)))   # syllables inside words
            conn.sendall((json.dumps({"type": "level", "v": round(v, 3)}) + "\n").encode()); time.sleep(0.033)
        for _ in range(60):                                                   # then silence
            conn.sendall((json.dumps({"type": "level", "v": 0.0}) + "\n").encode()); time.sleep(0.033)
        conn.close()
    threading.Thread(target=feed, daemon=True).start()
    r = subprocess.run(["node", str(UI/"debug/cdp.js"), PORT, str(UI/"debug/wave_steps.js")], env={**os.environ, "OUT": str(OUT)}, capture_output=True, text=True, timeout=60)
    print(r.stdout.strip()); print(r.stderr[-300:] if r.returncode else "")
finally:
    hud.terminate(); time.sleep(1); subprocess.run(["systemctl", "--user", "start", "kaz-ui.service"])
