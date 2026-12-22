# Installation — macOS and Linux preview

Prerequisites: macOS or Linux, terminal, Git, Python 3.12+ (uv can manage it), uv, official Codex CLI and Claude Code installed and authenticated separately. Follow their official installation guides. Do not paste credentials into Continuum. Apple Silicon is the initial target; Intel test later.

If Homebrew is already installed: `brew install uv`. Otherwise see https://docs.astral.sh/uv/getting-started/installation/.

From this repo:
```bash
uv sync
uv run continuum --help
uv run continuum doctor
uv run pytest
uv run ruff check .
uv run mypy src
```

Install global development command:
```bash
uv tool install --python '>=3.12' --editable .
continuum --version
```

If PATH needs setup: `uv tool update-shell`, then open a fresh terminal. To avoid a name conflict, package distribution is continuum-local and executable continuum. Name availability not checked for public registries. If installed from repo with --editable, keep the source folder. For installs without editable mode, update with uv tool install --python '>=3.12' --force . from the new revision. Uninstall with uv tool uninstall continuum-local; this does not remove per-project state. No admin privileges required by Continuum.

Later: a signed/verified Homebrew tap or formula after tests. `brew install continuum` is a future goal, not an available formula.

Troubleshooting: missing binaries → follow official install docs; unknown quota → not a failure; incompatible version → update only after discovery; authentication failure → use official provider login separately.

## Verified versions on the target Mac

The user-level command was updated on 2026-12-21 from the verified wheel.
All 17 installed Python modules matched the workspace at installation.
That build predates the SessionEnd and helper checks. Use the same
updated checkout for the hook and watch when testing `--after-exit`. Simulated manual
and automatic local handoffs passed in a disposable Git project. The version remains
0.1.0.dev0 across development builds.

The user-level install was verified on macOS arm64 with Python 3.14.5,
uv 0.11.14 and Git 2.54.0. The isolated installation and simulated roundtrip
also passed with Python 3.12.13. Manual capture was exercised with Codex CLI
0.178.0 and Claude Code 2.1.352 and 2.1.353. On 2026-12-21 the updated
wheel passed isolated installation on macOS arm64 with Python 3.12 and
3.14. Local automatic handoff preparation worked in both directions.
Managed launch remains fixture-only. See [Provider discovery](PROVIDER_DISCOVERY.md) for
the evidence and [MVP acceptance](MVP.md) for open native checks.

Generated hooks reference the Python executable from the installation that
created them. In existing projects, keep using that installation or explicitly
review and update the commands before switching to the user-level install.

## Verify installation in disposable projects

Run `.venv/bin/python scripts/check_install.py` from the source checkout after
`uv sync`. The test uses a temporary tool directory, executable directory and
cache. It downloads dependencies and installs the package without editable
mode. It runs init and task in nested folders of two disposable Git repositories,
then checks independent handoffs and unchanged AGENTS.md and CLAUDE.md.
In one repository it executes generated hook commands with simulated native
input, keeps two uncommitted fixture files, and checks incremental returns
to both providers, model preferences, exact prompt export and stale revision
rejection. It also checks for the sound option and prepares local automatic
handoffs in both directions without history. The test removes its temporary
directory on exit. It makes no
provider requests and requires no provider login.
Use `--python 3.12` to test the minimum supported minor version. A missing
interpreter is downloaded into the temporary test directory.
Keep the Python constraint quoted. On the first Mac test uv selected Python
3.11 without this constraint.

## Linux preview

Verified on Ubuntu 26.04.1 LTS aarch64, kernel 7.0.0-48-generic, in a
temporary Multipass VM with Git 2.53.0, uv 0.11.14 and CPython 3.12.13.
The full local suite and isolated wheel installation passed, including
process recovery and simulated capture. Native Codex 0.178.0 and Claude
Code 2.1.353 binaries started for version checks. Native authenticated
turns remain unverified. Other distributions and x86_64 need separate
validation.

Use a local filesystem with POSIX locks. From the checkout, install
with `uv tool install --python 3.12 .` or install the locally built wheel
with `uv tool install --python 3.12 dist/continuum_local-0.1.0.dev0-py3-none-any.whl`.
Run `continuum doctor` and follow the [manual checklist](MANUAL_TESTS.md).
On systems with umask 0002, ensure any manually created config and
hook files are owner-controlled. Continuum refuses group-writable files.
For development, reproduce the checks with the following commands.

```bash
uv sync --locked --python 3.12
.venv/bin/pytest -xq
uv build --wheel
.venv/bin/python scripts/check_install.py --python 3.12 --wheel dist/continuum_local-0.1.0.dev0-py3-none-any.whl
```

The installer check reports the distribution when available, architecture
and kernel. It verifies owner-only state (0700 directory and 0600 database),
both simulated hook pairs and exact UTF-8 output. On Linux it also checks
that `--clipboard` fails without printing the prompt. Use
`continuum export claude 1 --stdout` with the current provider and revision
for terminal transfer. No desktop or clipboard service is required.
