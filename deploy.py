"""Back up /main.py, verify a staged upload and install the game for autostart."""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from run import build, ROOT


def remote(port, *args):
    cmd = [sys.executable, "-m", "mpremote", "connect", port, *map(str,args)]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = result.stdout.decode("utf-8", errors="replace").strip()
    if result.returncode:
        raise RuntimeError(out or "mpremote failed")
    return out


def deploy(port, path, backups, call=remote):
    print("Checking", port, "and st7789py ...", flush=True)
    response = call(port, "exec", "import os, st7789py\nprint('EV2_MAIN=' + str(int('main.py' in os.listdir('/'))))")
    flags = [r.strip() for r in response.splitlines() if r.startswith('EV2_MAIN=')]
    if flags not in (['EV2_MAIN=0'], ['EV2_MAIN=1']):
        raise RuntimeError("Board preflight failed: " + response)
    existing = flags[0].endswith('1')
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    tmp = "/ev2_" + stamp + ".tmp"
    old = "/ev2_" + stamp + ".old"
    if existing:
        directory = backups / stamp
        directory.mkdir(parents=True)
        backup = directory / "main.py"
        call(port, "fs", "cp", ":/main.py", backup)
        if not backup.exists():
            raise RuntimeError("Backup not received. No changes made.")
        print("Backup:", backup, flush=True)
        if backup.read_bytes()==path.read_bytes():
            print("Already installed. Restarting.")
            call(port,"reset")
            return
    print("Uploading and verifying",path.name,flush=True)
    with TemporaryDirectory() as d:
        received = Path(d)/"readback.py"
        call(port,"fs","cp",path,":"+tmp)
        call(port,"fs","cp",":"+tmp,received)
        if received.read_bytes()!=path.read_bytes():
            raise RuntimeError("Readback mismatch. Existing main.py is unchanged.")
    # Keep the old file available until the verified copy takes its place.
    script = """import os
tmp = %r
old = %r
existing = %r
if existing != ('main.py' in os.listdir('/')):
    raise RuntimeError('File list changed')
if existing:
    os.rename('/main.py',old)
try:
    os.rename(tmp,'/main.py')
except OSError:
    if existing:
        os.rename(old,'/main.py')
    raise
if existing:
    os.remove(old)
if hasattr(os, 'sync'):
    os.sync()
print('EV2_INSTALLED')
""" % (tmp, old, existing)
    result = call(port,"exec",script)
    if "EV2_INSTALLED" not in result.splitlines():
        raise RuntimeError("Unable to confirm installation: " + result)
    call(port,"reset")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",default="COM6")
    args = parser.parse_args()
    try:
        deploy(args.port, build(), ROOT/"backups")
    except (RuntimeError,OSError) as exc:
        print(exc,file=sys.stderr)
        sys.exit(1)
