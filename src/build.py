"""Build a standalone profile or a project of relative placements."""
import argparse

from tools.build_cli import show_preview, show_project
from tools.build_settings import load_build, load_connection, load_profile
from tools.landscape import ensure_original, entity_tag
from tools.orientation import OrientedBuilder
from tools.project_landscape import ensure_project_originals
from tools.project_settings import load_project, resolve_project


def run_build(profile):
  from tools.rcon_helper import MinecraftBuilder

  connection = load_connection()
  builder = load_build(profile.build)
  mc = MinecraftBuilder(connection.host, connection.port, connection.password)
  try:
    snapshot = ensure_original(mc, profile, builder.bounds(profile), refresh=True)
    mc.entity_tag = entity_tag(snapshot)
    builder.build(mc, profile)
  finally:
    mc.close()


def run_project(project, placements):
  from tools.rcon_helper import MinecraftBuilder

  connection = load_connection()
  mc = MinecraftBuilder(connection.host, connection.port, connection.password)
  try:
    snapshots = ensure_project_originals(mc, project, placements)
    for (placement, profile), snapshot in zip(placements, snapshots):
      print(f"Building placement: {placement.name} | Alpha: {placement.alpha}°")
      mc.entity_tag = entity_tag(snapshot)
      design = load_build(profile.build)
      oriented = OrientedBuilder(mc, profile.origin, placement.alpha, design.bounds(profile))
      design.build(oriented, profile)
  finally:
    mc.close()


def run_command(args):
  if getattr(args, "project", None):
    project = load_project(args.project)
    placements = resolve_project(project)
    show_project(project, placements)
    if not args.preview:
      run_project(project, placements)
    return
  profile = load_profile(args.profile)
  show_preview(profile)
  if args.preview:
    return
  run_build(profile)


def create_parser():
  parser = argparse.ArgumentParser(description=__doc__)
  target = parser.add_mutually_exclusive_group(required=True)
  target.add_argument("--profile", help="Named standalone profile")
  target.add_argument("--project", help="Named project of relative placements")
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
