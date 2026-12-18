"""Temporary macOS installation smoke test, isolated from the user's tool directory."""

import os
import subprocess
import tempfile
from pathlib import Path


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="continuum-install-") as directory:
        root = Path(directory).resolve()
        binary = root / "bin" / "continuum"
        env = dict(
            os.environ,
            UV_CACHE_DIR=str(root / "cache"),
            UV_TOOL_DIR=str(root / "tools"),
            UV_TOOL_BIN_DIR=str(binary.parent),
        )
        subprocess.run(
            ["uv", "tool", "install", "--no-config", "--python", ">=3.12", "."],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            check=True,
        )
        for name in ("alpha", "beta"):
            repo = root / name
            nested = repo / "nested"
            nested.mkdir(parents=True)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            (repo / ".gitignore").write_text(".continuum/\n")
            for file in ("AGENTS.md", "CLAUDE.md"):
                (repo / file).write_text(name)
            subprocess.run([binary, "init"], cwd=nested, check=True)
            assert (repo / ".continuum/state.db").is_file()
            assert not (nested / ".continuum").exists()
            subprocess.run([binary, "task", f"Task for {name}"], cwd=nested, check=True)
        for name, other in (("alpha", "beta"), ("beta", "alpha")):
            repo = root / name
            body = subprocess.check_output([binary, "handoff"], cwd=repo, text=True)
            assert f"Task for {name}" in body and f"Task for {other}" not in body
            for file in ("AGENTS.md", "CLAUDE.md"):
                assert (repo / file).read_text() == name
        print("Isolated installation and two independent Git projects verified.")


if __name__ == "__main__":
    main()
