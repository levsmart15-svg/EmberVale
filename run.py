"""Build the on-device game from the same sources used by Play.cmd."""
import argparse
import ast
from pathlib import Path
import subprocess
import sys
import textwrap

ROOT = Path(__file__).resolve().parent
FILES = ("ev2_boot", "ev2_world", "ev2_save", "ev2_game", "ev2_video",
         "ev2_sound", "ev2_i2s", "play")


def board_source(name):
    path = ROOT / (name + ".py")
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines()
    # Each shared module imports its dependencies on PC. The board runs one
    # namespace, so local imports are already satisfied by the previous chunks.
    for node in reversed(ast.parse(source, filename=str(path)).body):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("ev2_"):
            del lines[node.lineno-1:node.end_lineno]
        elif name == "ev2_video" and isinstance(node, ast.Assign) and any(
                isinstance(t,ast.Name) and t.id=="PC" for t in node.targets):
            del lines[node.lineno-1:node.end_lineno]
        elif isinstance(node, ast.If) and isinstance(node.test,ast.Name) and node.test.id=="PC":
            start = node.orelse[0].lineno-1 if node.orelse else node.end_lineno
            body = textwrap.dedent("\n".join(lines[start:node.end_lineno]))
            lines[node.lineno-1:node.end_lineno] = body.splitlines()
    # Keep the line layout of the reference build, including the blank
    # line between the last Viper kernel and the audio driver.
    return "\n".join(lines).strip() + ("\n" if name == "ev2_sound" else "")


def build():
    code = "\n\n".join(board_source(name) for name in FILES) + "\n"
    target = ROOT / "ember_lite.py"
    compile(code, str(target), "exec")
    target.write_bytes(code.encode("utf-8"))
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default="COM6")
    parser.add_argument("--build-only", action="store_true")
    args = parser.parse_args()
    path = build()
    print("Built", path, flush=True)
    if not args.build_only:
        sys.exit(subprocess.call([sys.executable, "-m", "mpremote",
                                  "connect", args.port, "run", str(path)]))
