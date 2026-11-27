"""Restore locally saved landscapes for a profile or project."""
import argparse

from tools.build_settings import load_connection
from tools.landscape import load_original, restore_original, snapshot_path
from tools.plot_snapshot import volume
from tools.project_landscape import load_project_originals


def show_snapshot(name, snapshot, path=None):
  low, high = snapshot["bounds"]
  print(f"Profile: {name}")
  print(f"Snapshot: {path if path is not None else snapshot_path(name)}")
  print(f"Captured: {snapshot['created_at']}")
  print(f"Restore bounds (inclusive): {tuple(low)} through {tuple(high)}")
  print(f"Blocks: {volume(snapshot['bounds']):,}")


def reset_project(name, preview=False):
  manifest, originals = load_project_originals(name)
  print(f"Project: {name}")
  origin = manifest["project"]["origin"]
  print(f"Saved origin: X={origin['x']}, Y={origin['y']}, Z={origin['z']}")
  for placement, snapshot, path in originals:
    show_snapshot(placement, snapshot, path)
  if preview:
    return
  from tools.rcon_helper import MinecraftBuilder

  connection = load_connection()
  mc = MinecraftBuilder(connection.host, connection.port, connection.password)
  try:
    for placement, snapshot, _ in reversed(originals):
      print(f"Restoring placement: {placement}")
      restore_original(mc, snapshot)
  finally:
    mc.close()
  print("Original project landscapes restored.")


def run_command(args):
  if getattr(args, "project", None):
    reset_project(args.project, args.preview)
    return
  snapshot = load_original(args.profile)
  show_snapshot(args.profile, snapshot)
  if args.preview:
    return
  from tools.rcon_helper import MinecraftBuilder

  connection = load_connection()
  mc = MinecraftBuilder(connection.host, connection.port, connection.password)
  try:
    restore_original(mc, snapshot)
  finally:
    mc.close()
  print("Original landscape restored.")


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  target = parser.add_mutually_exclusive_group(required=True)
  target.add_argument("--profile", help="Profile whose original landscape to restore")
  target.add_argument("--project", help="Project whose original landscapes to restore")
  parser.add_argument("--preview", action="store_true", help="Show the saved plot without connecting")
  args = parser.parse_args()
  try:
    run_command(args)
  except (ValueError, OSError) as exc:
    parser.error(str(exc))


if __name__ == "__main__":
  main()
