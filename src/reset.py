"""Restore a profile's locally saved original landscape."""
import argparse

from tools.build_settings import load_connection
from tools.landscape import load_original, restore_original, snapshot_path
from tools.plot_snapshot import volume


def show_snapshot(name, snapshot):
  low, high = snapshot["bounds"]
  print(f"Profile: {name}")
  print(f"Snapshot: {snapshot_path(name)}")
  print(f"Captured: {snapshot['created_at']}")
  print(f"Restore bounds (inclusive): {tuple(low)} through {tuple(high)}")
  print(f"Blocks: {volume(snapshot['bounds']):,}")


def run_command(args):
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
  parser.add_argument("--profile", required=True, help="Profile whose original landscape to restore")
  parser.add_argument("--preview", action="store_true", help="Show the saved plot without connecting")
  args = parser.parse_args()
  try:
    run_command(args)
  except (ValueError, OSError) as exc:
    parser.error(str(exc))


if __name__ == "__main__":
  main()
