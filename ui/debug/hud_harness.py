"""Dev-only: launch a separate HUD, drive it over CDP, screenshot every state. Own sockets: the live daemon is untouched."""
import asyncio, json, os, socket, subprocess, sys, threading, time
from pathlib import Path

UI = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("OUT", "/tmp/kaz-hud-shots")); OUT.mkdir(parents=True, exist_ok=True)
UI_SOCK, AI_SOCK, PORT = "/tmp/kaz-ui-test.sock", "/tmp/kaz-ai-test.sock", "9333"
received: list[str] = []

def mock_ai_server():
    async def on_conn(r, w):
        line = (await r.readline()).decode().strip()
        received.append(line); w.close()
    async def main():
        try: os.unlink(AI_SOCK)
        except FileNotFoundError: pass
        srv = await asyncio.start_unix_server(on_conn, path=AI_SOCK)
        async with srv: await srv.serve_forever()
    threading.Thread(target=lambda: asyncio.run(main()), daemon=True).start()

def push(evt):
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(UI_SOCK); s.sendall((json.dumps(evt) + "\n").encode())

def cdp(script):
    r = subprocess.run(["node", str(UI / "debug" / "cdp.js"), PORT, str(UI / "debug" / script)],
                       env={**os.environ, "OUT": str(OUT)}, capture_output=True, text=True, timeout=90)
    print(r.stdout.strip()); 
    if r.returncode: print(r.stderr[-600:])

subprocess.run(["systemctl", "--user", "stop", "kaz-ui.service"]); time.sleep(2)
mock_ai_server(); time.sleep(0.5)
env = {**os.environ, "KAZ_UI_SOCK": UI_SOCK, "KAZ_AI_SOCK": AI_SOCK, "KAZ_UI_DEBUG": "1"}
hud = subprocess.Popen([str(UI / "node_modules/.bin/electron"), ".", "--ozone-platform=x11", f"--remote-debugging-port={PORT}",
                        "--user-data-dir=/tmp/kaz-hud-test"], cwd=UI, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
lines = []
threading.Thread(target=lambda: [lines.append(l.rstrip()) for l in hud.stdout], daemon=True).start()
try:
    for _ in range(40):
        if os.path.exists(UI_SOCK): break
        time.sleep(0.3)
    time.sleep(2)
    print("=== typing / hover / auto-close ==="); cdp("hud_steps.js")
    print("\n=== ask panel / reply card ===")
    push({"type": "selection", "text": "TypeError: Cannot read properties of undefined (reading 'map') at renderList (app.js:42:18)"})
    threading.Timer(4.5, lambda: push({"type": "reply", "text": "This error means the code tried to loop over a list that does not exist yet. Check that the data is loaded before you call map on it."})).start()
    cdp("hud_steps2.js")
finally:
    hud.terminate(); time.sleep(1)
    subprocess.run(["systemctl", "--user", "start", "kaz-ui.service"])
print("\n=== messages the HUD sent to the daemon ==="); [print("  ", m[:150]) for m in received]
print("=== HUD debug lines ==="); [print("  ", l) for l in lines if "DEBUG" in l]
print("screenshots:", sorted(p.name for p in OUT.glob("*.png")))
