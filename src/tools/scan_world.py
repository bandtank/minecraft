"""Server-side reader used by the workstation's build and reset commands."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys

import nbtlib

from .environment import ROOT
from .plot_snapshot import capture
from .structure_templates import install_templates, remove_templates


def world_directory(override=None):
  if override:
    return Path(override).resolve()
  name = "world"
  for line in (ROOT / "server" / "server.properties").read_text().splitlines():
    key, separator, value = line.partition("=")
    if separator and key.strip() == "level-name":
      name = value.strip()
  return (ROOT / "server" / name).resolve()


def world_identity(directory):
  directory = Path(directory).resolve()
  level = nbtlib.load(directory / "level.dat")
  data = level.get("Data", level)
  generation_file = directory / "data" / "minecraft" / "world_gen_settings.dat"
  if generation_file.is_file():
    generation = nbtlib.load(generation_file)
    seed = generation.get("data", generation).get("seed")
  else:
    seed = data.get("WorldGenSettings", {}).get("seed", data.get("RandomSeed"))
  if seed is None:
    raise ValueError("Could not read the world's seed for snapshot identity.")
  seed_hash = hashlib.sha256(str(int(seed)).encode()).hexdigest()
  key = str(directory) + "\n" + seed_hash
  return {"path": str(directory), "key": hashlib.sha256(key.encode()).hexdigest(), "seed_hash": seed_hash}


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  action = parser.add_mutually_exclusive_group(required=True)
  action.add_argument("--describe", action="store_true")
  action.add_argument("--scan", nargs=6, type=int, metavar="COORD")
  action.add_argument("--install", action="store_true")
  action.add_argument("--remove", metavar="SNAPSHOT_ID")
  parser.add_argument("--world", help="Override the world directory from server.properties")
  args = parser.parse_args()
  directory = world_directory(args.world)
  identity = world_identity(directory)
  if args.describe:
    print(json.dumps(identity))
    return
  if args.remove:
    remove_templates(directory, args.remove)
    return
  if args.scan:
    bounds = [args.scan[:3], args.scan[3:]]
    snapshot = capture(directory, bounds)
    snapshot["world_identity"] = identity
    sys.stdout.buffer.write(gzip.compress(json.dumps(snapshot).encode()))
    return
  snapshot = json.loads(gzip.decompress(sys.stdin.buffer.read()))
  if snapshot["world_identity"] != identity:
    raise ValueError("The snapshot belongs to a different world.")
  print(json.dumps(install_templates(snapshot, directory)))


if __name__ == "__main__":
  main()
