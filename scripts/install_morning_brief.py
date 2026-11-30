"""Manage this Mac user's earnings captures with launchd. Run from the project's virtualenv."""

import argparse
import os
from pathlib import Path
import plistlib
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LABEL = "in.traderesearchdesk.quarterly-brief"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
DOMAIN = f"gui/{os.getuid()}"
SERVICE = f"{DOMAIN}/{LABEL}"


def launchctl(*args, check=True):
    return subprocess.run(["/bin/launchctl", *args], capture_output=True, text=True, check=check)


def config():
    zone = Path("/etc/localtime").resolve().as_posix()
    if not zone.endswith(("/Asia/Kolkata", "/Asia/Calcutta")):
        raise SystemExit("The scheduler uses Mac local time. Set the Mac to India Standard Time before installing.")
    logs = Path.home() / "Library" / "Logs" / "Trade Research Desk"
    logs.mkdir(mode=0o700, parents=True, exist_ok=True)
    return {"Label": LABEL, "ProgramArguments": [str(ROOT / ".venv/bin/python"), "-m", "backend.app.exchange_brief"],
            "WorkingDirectory": str(ROOT), "StartCalendarInterval": [{"Hour": hour, "Minute": minute}
                for hour, minute in ((6, 0), (21, 0), (23, 50))],
            "StandardOutPath": str(logs / "quarterly-brief.log"), "StandardErrorPath": str(logs / "quarterly-brief.err"),
            "Umask": 0o077, "ProcessType": "Background"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "status", "uninstall", "run-now"), default="install", nargs="?")
    action = parser.parse_args().action
    if sys.platform != "darwin":
        raise SystemExit("This scheduler requires macOS. Other hosts can schedule python -m backend.app.exchange_brief at 06:00 IST.")
    if action == "status":
        result = launchctl("print", SERVICE, check=False)
        print(result.stdout or result.stderr)
        return result.returncode
    if action == "run-now":
        launchctl("kickstart", SERVICE)
        return 0
    current = PLIST.read_bytes() if PLIST.exists() else None
    if current:
        previous = plistlib.loads(current)
        if previous.get("WorkingDirectory") != str(ROOT) or previous.get("Label") != LABEL:
            raise SystemExit(f"An existing scheduler with this name belongs to another workspace: {PLIST}")
    loaded = launchctl("print", SERVICE, check=False).returncode == 0
    if loaded and not current:
        raise SystemExit("A loaded service already owns this label. Inspect it with the status command.")
    if action == "uninstall":
        if loaded:
            launchctl("bootout", SERVICE)
        PLIST.unlink(missing_ok=True)
        return 0
    desired = plistlib.dumps(config())
    if current != desired:
        PLIST.parent.mkdir(parents=True, exist_ok=True)
        temp = PLIST.with_suffix(".tmp")
        with open(temp, "xb") as file:
            os.chmod(temp, 0o600)
            file.write(desired)
        temp.replace(PLIST)
        if loaded:
            launchctl("bootout", SERVICE)
            loaded = False
    if not loaded:
        launchctl("bootstrap", DOMAIN, str(PLIST))
    print("Registered daily captures at 06:00, 21:00 and 23:50 IST.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.stderr.strip() or str(exc)) from None
