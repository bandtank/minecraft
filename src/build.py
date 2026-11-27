"""Run any named build using an explicit placement profile."""
import argparse

from tools.build_cli import show_preview
from tools.build_settings import load_build, load_connection, load_profile
from tools.landscape import ensure_original, entity_tag


def run_build(profile):
  from tools.rcon_helper import MinecraftBuilder

  connection = load_connection()
  builder = load_build(profile.build)
  mc = MinecraftBuilder(connection.host, connection.port, connection.password)
  try:
    snapshot = ensure_original(mc, profile, builder.bounds(profile))
    mc.entity_tag = entity_tag(snapshot)
    builder.build(mc, profile)
  finally:
    mc.close()


def run_command(args):
  profile = load_profile(args.profile)
  show_preview(profile)
  if args.preview:
    return
  run_build(profile)


def create_parser():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--profile", required=True, help="Named placement profile")
  parser.add_argument(
    "--preview", action="store_true", help="Show settings and bounds without connecting"
  )
  return parser


def main():
  parser = create_parser()
  args = parser.parse_args()
  try:
    run_command(args)
  except (ValueError, OSError) as exc:
    parser.error(str(exc))


if __name__ == "__main__":
  main()
