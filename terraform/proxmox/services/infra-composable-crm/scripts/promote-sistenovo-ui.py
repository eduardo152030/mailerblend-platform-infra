"""Promote just the reviewed CRM UI; retain API, worker and database state."""
import os
from pathlib import Path
import re
import runpy
import socket
import subprocess as sp
import sys


def main():
    os.umask(0o077)
    stage = Path(__file__).resolve().parent
    mode, revision = sys.argv[1:]
    if (socket.gethostname() != "infra-composable-crm" or
        not re.fullmatch(r"[a-f0-9]{40}", revision) or
        stage != Path("/opt/sistenovo-ui-hotfix") / revision):
        raise SystemExit("Unexpected CRM UI deployment host, path, or revision")
    helpers = runpy.run_path(str(stage / "promote-sistenovo-crm.py"))
    ui = helpers["UI"]
    config = helpers["UI_CONFIG"]
    root = helpers["UI_ROOT"]
    envfile = root / ".env"
    inspect = helpers["inspect"]
    compose = helpers["compose"]
    expected = f"infra-composable-crm/crm-ui:{revision}"
    ready = f"http://{helpers['BIND']}:18089"
    current = inspect(ui)
    before = stage / "before.env"
    before_image = stage / "before-image.txt"
    candidate_env = stage / "candidate.env"
    if mode == "prepare":
        if before.exists():
            raise SystemExit("Existing backup in this stage")
        settings = envfile.read_text()
        if settings.strip() != f"CRM_UI_IMAGE={current['Config']['Image']}":
            raise RuntimeError("Runtime image differs from the declared image")
        before.write_text(settings)
        before_image.write_text(current["Image"])
        (stage / "before.yml").write_bytes(config.read_bytes())
        key = helpers["validate_anon"]()
        source = stage / helpers["SERVICE_PATH"] / "compose/crm-ui"
        with (stage / "build.log").open("xb") as log:
            sp.run(["docker", "build", "--tag", expected, "--build-arg", f"CRM_UI_REVISION={revision}",
                    "--build-arg", "VITE_CRM_AUTH_ANON_KEY", str(source)], check=True,
                   env={**os.environ, "VITE_CRM_AUTH_ANON_KEY": key}, stdout=log, stderr=sp.STDOUT)
        (stage / "candidate-image.txt").write_text(inspect(expected)["Id"])
        candidate_env.write_text(f"CRM_UI_IMAGE={expected}\n")
        print("PASS built reviewed revision and preserved UI rollback artifacts")
        return
    if mode != "promote":
        raise SystemExit("Expected prepare or promote")
    if (before_image.read_text() != current["Image"] or before.read_bytes() != envfile.read_bytes()
        or (stage / "before.yml").read_bytes() != config.read_bytes()
        or (stage / "candidate-image.txt").read_text() != inspect(expected)["Id"]):
        raise RuntimeError("UI state changed after preflight")
    try:
        compose("crm-ui-release", config, "crm-ui", dotenv=candidate_env)
        result = runpy.run_path(str(stage / "verify-sistenovo-ui.py"))
        print(result["verify"](revision, ready, helpers["ORIGIN"]))
        staged = root / ".env.ui-hotfix"
        staged.write_bytes(candidate_env.read_bytes())
        staged.replace(envfile)
    except BaseException:
        compose("crm-ui-release", config, "crm-ui", dotenv=before)
        raise
    print("PASS CRM UI hotfix active and verified at both origins")


if __name__ == "__main__":
    main()
