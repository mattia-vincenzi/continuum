"""Read-only preferences. Never take permissions or launch instructions from TOML."""

import os
import stat
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    warn_at: int = 80
    budget: int = 12288


def read_config(path: Path) -> dict[str, int]:
    if path.parent.is_symlink():
        raise ValueError("Unsafe configuration directory.")
    try:
        info = path.lstat()
    except FileNotFoundError:
        return {}
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_nlink != 1
        or info.st_mode & 0o022
    ):
        raise ValueError("Use an owner-controlled regular config.toml file.")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not os.path.samestat(info, os.fstat(fd)):
            raise ValueError("Configuration changed while opening.")
        raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError("Configuration exceeds 16 KiB.")
    try:
        values = tomllib.loads(raw.decode())
    except ValueError:
        raise ValueError("Invalid UTF-8 TOML configuration.") from None
    limits = {"warn_at": (1, 100), "budget": (4096, 32768)}
    for key, value in values.items():
        if key not in limits or type(value) is not int:
            raise ValueError("Only integer warn_at and budget settings are supported.")
        low, high = limits[key]
        if not low <= value <= high:
            raise ValueError(f"{key} must be between {low} and {high}.")
    return values


def load(root: Path) -> Settings:
    global_file = Path.home() / ".config" / "continuum" / "config.toml"
    local_file = root / ".continuum" / "config.toml"
    return Settings(**(read_config(global_file) | read_config(local_file)))
