"""Dev-only: verify the island music indicator (colour cycle, hover track + pause button, pause click -> daemon command)."""
import json, os, socket, subprocess, threading, time
from pathlib import Path
UI = Path(__file__).resolve().parents[1]; OUT = Path("/tmp/kaz-hud-shots"); OUT.mkdir(exist_ok=True)
UI_SOCK, AI_SOCK, PORT = "/tmp/kaz-ui-test3.sock", "/tmp/kaz-ai-test3.sock", "9335"
got = []
def fake_daemon():
    if os.path.exists(AI_SOCK): os.unlink(AI_SOCK)
    srv = socket.socket(socket.AF_UNIX); srv.bind(AI_SOCK); srv.listen(5); srv.settimeout(40)
    while True:
        try: c, _ = srv.accept()
        except Exception: return
        got.append(c.recv(200).decode().strip()); c.close()
def push(evt):
    with socket.socket(socket.AF_UNIX) as s: s.connect(UI_SOCK); s.sendall((json.dumps(evt) + "\n").encode())
threading.Thread(target=fake_daemon, daemon=True).start()
subprocess.run(["systemctl", "--user", "stop", "kaz-ui.service"]); time.sleep(1.5)
env = {**os.environ, "KAZ_UI_SOCK": UI_SOCK, "KAZ_AI_SOCK": AI_SOCK}
hud = subprocess.Popen([str(UI/"node_modules/.bin/electron"), ".", "--ozone-platform=x11", f"--remote-debugging-port={PORT}", "--user-data-dir=/tmp/kaz-hud-test3"],
                       cwd=UI, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(40):
        if os.path.exists(UI_SOCK): break
        time.sleep(0.3)
    time.sleep(2)
    threading.Thread(target=lambda: (time.sleep(3.2), push({"type": "music", "playing": True, "title": "Starboy", "artist": "The Weeknd"})), daemon=True).start()
    r = subprocess.run(["node", str(UI/"debug/cdp.js"), PORT, str(UI/"debug/music_steps.js")], env={**os.environ, "OUT": str(OUT)}, capture_output=True, text=True, timeout=60)
    print(r.stdout.strip()); print(r.stderr[-300:] if r.returncode else "")
    time.sleep(1); print("daemon received:", got)
finally:
    hud.terminate(); time.sleep(1); subprocess.run(["systemctl", "--user", "start", "kaz-ui.service"])
