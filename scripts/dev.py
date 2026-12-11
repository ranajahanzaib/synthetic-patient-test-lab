from __future__ import annotations
import os, socket, subprocess, time

def available(start: int, end: int) -> int:
    for port in range(start, end):
        with socket.socket() as sock:
            try: sock.bind(("127.0.0.1", port))
            except OSError: continue
            return port
    raise SystemExit(f"No available port in {start}-{end-1}")
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
web_port, api_port = available(3000, 3100), available(8000, 8100)
api_env = {**os.environ, "PYTHONPATH": os.path.join(root, "services/api"), "FHIR_WORKBENCH_HOME": root}
with open("/tmp/fhir-workbench-api.log", "w") as log:
    api = subprocess.Popen([os.path.join(root, ".venv/bin/uvicorn"), "fhir_workbench.api:app", "--host", "127.0.0.1", "--port", str(api_port)], cwd=root, env=api_env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
web_env = {**os.environ, "NEXT_PUBLIC_API_URL": f"http://localhost:{api_port}", "WATCHPACK_POLLING": "true"}
with open("/tmp/fhir-workbench-web.log", "w") as log:
    web = subprocess.Popen(["pnpm", "dev", "--webpack", "-p", str(web_port)], cwd=os.path.join(root, "apps/web"), env=web_env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
time.sleep(5)
web_log = open("/tmp/fhir-workbench-web.log").read()
mode = "development"
if "EMFILE" in web_log or "unable to start FSEvent stream" in web_log or web.poll() is not None:
    web.terminate()
    with open("/tmp/fhir-workbench-web.log", "w") as log:
        build = subprocess.run(["pnpm", "build"], cwd=os.path.join(root, "apps/web"), env=web_env, stdout=log, stderr=subprocess.STDOUT, check=False)
    if build.returncode:
        print(open("/tmp/fhir-workbench-web.log").read())
        raise SystemExit("Next.js dev watchers could not start and the production preview build failed too.")
    with open("/tmp/fhir-workbench-web.log", "a") as log:
        web = subprocess.Popen(["pnpm", "start", "-p", str(web_port)], cwd=os.path.join(root, "apps/web"), env=web_env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    mode = "production preview (development watchers unavailable)"
print(f"FHIR Workbench: http://localhost:{web_port}")
print(f"API docs: http://localhost:{api_port}/docs")
print(f"Web mode: {mode}")
print("Logs: /tmp/fhir-workbench-web.log and /tmp/fhir-workbench-api.log")
