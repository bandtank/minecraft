"""Connection settings, named placement profiles, and build discovery."""
import hashlib
import importlib.util
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
import shlex
import sys

from .environment import load_environment

ROOT = Path(__file__).resolve().parents[2]
PROFILES_DIR = ROOT / "profiles"
BUILDS_DIR = ROOT / "src" / "builds"


def check_name(name):
  if not isinstance(name, str) or not name.strip():
    raise ValueError("Enter a name.")
  if name in (".", "..") or "/" in name or "\0" in name:
    raise ValueError("Names must be a single file or folder name.")
  return name


@dataclass
class Origin:
  x: int = 0
  y: int = 80
  z: int = 0


@dataclass
class BuildProfile:
  name: str
  build: str
  origin: Origin = field(default_factory=Origin)
  settings: dict = field(default_factory=dict)

  def validate(self):
    check_name(self.name)
    check_name(self.build)
    if not isinstance(self.origin, Origin) or any(type(v) is not int for v in vars(self.origin).values()):
      raise ValueError("Origin coordinates must be integers.")
    if not isinstance(self.settings, dict):
      raise ValueError("Settings must be an object.")
    load_build(self.build).validate(self)
    return self


def list_builds():
  return sorted(p.parent.name for p in BUILDS_DIR.glob("*/builder.py"))


def load_build(name):
  check_name(name)
  directory = BUILDS_DIR / name
  if not (directory / "builder.py").is_file():
    raise ValueError(f"Build '{name}' not found in src/builds/.")
  # A package per named build allows its source files to use relative imports.
  package_id = hashlib.sha256(str(directory.resolve()).encode()).hexdigest()
  package_name = "_world_build_" + package_id
  spec = importlib.util.spec_from_file_location(
    package_name, directory / "__init__.py", submodule_search_locations=[str(directory)])
  package = importlib.util.module_from_spec(spec)
  sys.modules[package_name] = package
  spec.loader.exec_module(package)
  spec = importlib.util.spec_from_file_location(package_name + ".builder", directory / "builder.py")
  module = importlib.util.module_from_spec(spec)
  sys.modules[spec.name] = module
  spec.loader.exec_module(module)
  return module


def profile_path(name):
  return PROFILES_DIR / f"{check_name(name)}.json"


def load_profile(name):
  try:
    data = json.loads(profile_path(name).read_text())
    profile = BuildProfile(**{**data, "origin": Origin(**data["origin"])})
  except FileNotFoundError:
    raise ValueError(f"Profile '{name}' not found. Run python src/profiles.py create {shlex.quote(name)} to create it.") from None
  except (KeyError, TypeError, json.JSONDecodeError) as exc:
    raise ValueError(f"Invalid profile '{name}': {exc}") from None
  if profile.name != name:
    raise ValueError("Profile name must match its filename.")
  return profile.validate()


def save_profile(profile):
  profile.validate()
  path = profile_path(profile.name)
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(json.dumps(asdict(profile), indent=2) + "\n")
  return path


@dataclass
class Connection:
  host: str
  port: int
  password: str = field(repr=False)


def load_connection():
  load_environment()
  host = os.getenv("RCON_HOST", "127.0.0.1").strip()
  try:
    port = int(os.getenv("RCON_PORT", "25575"))
  except ValueError:
    raise ValueError("RCON_PORT must be an integer.") from None
  if not host or not 1 <= port <= 65535:
    raise ValueError("Set RCON_HOST and a RCON_PORT between 1 and 65535.")
  password = os.getenv("RCON_PASSWORD")
  if not password:
    raise ValueError("Set RCON_PASSWORD in .env, or run python src/connect.py.")
  return Connection(host, port, password)
