"""Capture original plots over SSH and restore them through vanilla RCON."""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time

from .build_settings import check_name
from .environment import ROOT, load_environment, require_setting
from .plot_snapshot import read_snapshot, volume, write_snapshot

SNAPSHOT_DIR = ROOT / ".snapshots"


@dataclass
class SSHSettings:
  host: str
  repo_dir: str
  world_dir: str | None = None


def ssh_settings():
  load_environment()
  return SSHSettings(
    require_setting("SERVER_SSH_HOST"),
    require_setting("SERVER_REPO_DIR"),
    os.getenv("SERVER_WORLD_DIR") or None,
  )


def remote_command(settings, arguments, payload=None):
  args = [".venv/bin/python", "-m", "src.tools.scan_world", *map(str, arguments)]
  if settings.world_dir:
    args.extend(["--world", settings.world_dir])
  command = f"cd {shlex.quote(settings.repo_dir)} && {shlex.join(args)}"
  try:
    result = subprocess.run(
      ["ssh", "-o", "BatchMode=yes", "-o", "ClearAllForwardings=yes", settings.host, command],
      input=payload, capture_output=True, timeout=300,
    )
  except subprocess.TimeoutExpired:
    raise OSError("Timed out waiting for the server snapshot helper.") from None
  if result.returncode:
    error = result.stderr.decode(errors="replace").strip()
    raise OSError(f"Server snapshot helper failed: {error}")
  return result.stdout


def snapshot_path(name):
  return SNAPSHOT_DIR / f"{check_name(name)}.json.gz"


def load_original(name):
  path = snapshot_path(name)
  if not path.is_file():
    raise ValueError(f"No original landscape snapshot exists for '{name}'.")
  return read_snapshot(path)


def checked_command(mc, command, expected):
  response = mc.cmd(command)
  if not isinstance(response, str) or not any(text in response.lower() for text in expected):
    raise ValueError(f"Minecraft rejected {command!r}: {response}")
  return response


def wait_for_chunks(mc, bounds):
  low, high = bounds
  for cx in range(low[0] // 16, high[0] // 16 + 1):
    for cz in range(low[2] // 16, high[2] // 16 + 1):
      deadline = time.monotonic() + 30
      command = f"execute in minecraft:overworld if loaded {cx * 16} {low[1]} {cz * 16}"
      while True:
        response = checked_command(mc, command, ("test passed", "test failed"))
        if "test passed" in response.lower():
          break
        if time.monotonic() >= deadline:
          raise ValueError(f"Chunk {cx}, {cz} did not finish loading.")
        time.sleep(0.1)


@contextmanager
def loaded_plot(mc, bounds):
  low, high = bounds
  chunks = (high[0] // 16 - low[0] // 16 + 1) * (high[2] // 16 - low[2] // 16 + 1)
  if chunks > 256:
    raise ValueError("The plot spans more than 256 chunks; reduce the build dimensions.")
  try:
    mc.forceload(low[0], low[2], high[0], high[2], enable=True)
    wait_for_chunks(mc, bounds)
    yield
  finally:
    mc.forceload(low[0], low[2], high[0], high[2], enable=False)


@contextmanager
def frozen_ticks(mc):
  response = checked_command(mc, "tick query", ("running normally", "frozen"))
  already_frozen = "frozen" in response.lower()
  try:
    if not already_frozen:
      checked_command(mc, "tick freeze", ("frozen",))
    yield
  finally:
    if not already_frozen:
      checked_command(mc, "tick unfreeze", ("unfrozen", "running normally"))


def verify_target(snapshot, settings, identity, bounds=None):
  if snapshot["source"] != asdict(settings) or snapshot["world_identity"] != identity:
    raise ValueError("The saved landscape belongs to a different SSH target or world.")
  if bounds is not None and snapshot["bounds"] != [list(point) for point in bounds]:
    raise ValueError("This profile already has an original landscape for another plot. Copy the profile for a new placement.")


def verify_live_world(mc, identity):
  response = mc.cmd("seed")
  match = re.search(r"Seed: \[(-?\d+)\]", response or "")
  if not match:
    raise ValueError(f"Could not identify the RCON world: {response}")
  seed_hash = hashlib.sha256(match[1].encode()).hexdigest()
  if seed_hash != identity["seed_hash"]:
    raise ValueError("RCON and SSH point to different worlds. Check the connection settings.")


def ensure_original(mc, profile, bounds, *, path=None, refresh=False):
  settings = ssh_settings()
  identity = json.loads(remote_command(settings, ["--describe"]))
  verify_live_world(mc, identity)
  path = Path(path) if path is not None else snapshot_path(profile.name)
  if path.exists():
    snapshot = read_snapshot(path)
    verify_target(snapshot, settings, identity, None if refresh else bounds)
    if not refresh:
      print(f"Using original landscape: {path}")
      return snapshot
    print(f"Restoring previous landscape: {path}")
    restore_original(mc, snapshot)

  print(f"Scanning {volume(bounds):,} blocks before building...")
  with loaded_plot(mc, bounds):
    saving_was_on = True
    try:
      response = checked_command(mc, "save-off", ("disabled", "already turned off"))
      saving_was_on = "already" not in response.lower()
      checked_command(mc, "save-all flush", ("saved the game",))
      payload = remote_command(settings, ["--scan", *bounds[0], *bounds[1]])
      snapshot = json.loads(gzip.decompress(payload))
      if snapshot["world_identity"] != identity or snapshot["bounds"] != [list(point) for point in bounds]:
        raise ValueError("The scanner returned a different world or plot.")
      snapshot["profile"] = asdict(profile)
      snapshot["source"] = asdict(settings)
      write_snapshot(path, snapshot)
    finally:
      if saving_was_on:
        checked_command(mc, "save-on", ("enabled", "already turned on"))
  print(f"Saved original landscape: {path}")
  return snapshot


def entity_tag(snapshot):
  return "world_build_" + snapshot["id"]


def restore_original(mc, snapshot):
  settings = ssh_settings()
  identity = json.loads(remote_command(settings, ["--describe"]))
  verify_target(snapshot, settings, identity)
  verify_live_world(mc, identity)
  payload = gzip.compress(json.dumps(snapshot).encode())
  try:
    templates = json.loads(remote_command(settings, ["--install"], payload))
    place_original(mc, snapshot, templates)
  finally:
    try:
      remote_command(settings, ["--remove", snapshot["id"]])
    except (OSError, subprocess.TimeoutExpired) as exc:
      print(f"Could not remove temporary server templates: {exc}", file=sys.stderr)


def place_original(mc, snapshot, templates):
  low, high = snapshot["bounds"]
  with loaded_plot(mc, snapshot["bounds"]), frozen_ticks(mc):
    # Remove only entities tagged by this plot's build, including those that wandered away.
    mc.cmd(f"execute in minecraft:overworld run kill @e[tag={entity_tag(snapshot)}]")
    clear = type(mc).__new__(type(mc))
    clear.cmd = lambda command: checked_command(
      mc, command, ("successfully filled", "no blocks were filled")
    )
    clear.safe_fill(*low, *high, "minecraft:air strict")
    for index, template in enumerate(templates, 1):
      x, y, z = template["origin"]
      command = f"place template {template['template']} {x} {y} {z} none none 1.0 0 strict"
      checked_command(mc, command, ("placed", "loaded template"))
      print(f"Restored landscape section {index}/{len(templates)}")
    checked_command(mc, "save-all flush", ("saved the game",))
