"""Create, edit, duplicate, rename, delete, and list named build placements."""
import argparse
import shlex
from dataclasses import replace

from tools.build_cli import prompt, show_preview
from tools.profile_rename import rename_profile
from tools.catalog import delete_profile
from tools.build_settings import (
  BuildProfile,
  Origin,
  PROFILES_DIR,
  list_builds,
  load_build,
  load_profile,
  profile_path,
  save_profile,
)

TABLE_HEADERS = ("PROFILE", "BUILD", "X", "Y", "Z")
TABLE_WIDTHS = (24, 24, 10, 10, 10)


def format_row(row):
  cells = []
  for column, (value, width) in enumerate(zip(row, TABLE_WIDTHS)):
    if len(value) > width:
      value = value[:width - 3] + "..."
    cell = value.ljust(width) if column < 2 else value.rjust(width)
    cells.append(cell)
  return " | ".join(cells)


def list_profiles():
  print(format_row(TABLE_HEADERS))
  print("-+-".join("-" * width for width in TABLE_WIDTHS))
  for path in sorted(PROFILES_DIR.glob("*.json")):
    profile = load_profile(path.stem)
    origin = profile.origin
    row = (profile.name, profile.build, str(origin.x), str(origin.y), str(origin.z))
    print(format_row(row))


def choose_build():
  builds = list_builds()
  if not builds:
    raise ValueError("Add a build under src/builds/<name>/ before creating a profile.")
  print("Available builds: " + ", ".join(builds))
  default = builds[0] if len(builds) == 1 else None
  build_name = prompt("Build design", default)
  load_build(build_name)
  return build_name


def create_profile():
  name = prompt("Profile name")
  if profile_path(name).exists():
    raise ValueError(
      f"Profile '{name}' already exists. Use python src/profiles.py edit {shlex.quote(name)}."
    )
  return BuildProfile(name=name, build=choose_build())


def copy_profile(source_name, name):
  if profile_path(name).exists():
    raise ValueError(f"Profile '{name}' already exists. Choose a new name for the copy.")
  source = load_profile(source_name)
  return replace(
    source,
    name=name,
    settings=dict(source.settings),
    origin=replace(source.origin),
  )


def prompt_origin(origin):
  x = prompt("Origin X", origin.x, int)
  y = prompt("Origin Y", origin.y, int)
  z = prompt("Origin Z", origin.z, int)
  return Origin(x, y, z)


def prompt_settings(profile, fields):
  settings = {}
  for key, (label, default) in fields.items():
    current = profile.settings.get(key, default)
    settings[key] = prompt(label, current, type(default))
  return settings


def edit_profile(profile):
  builder = load_build(profile.build)
  print(f"Profile: {profile.name} | Build: {profile.build}")
  print("Enter keeps displayed values.")
  while True:
    origin = prompt_origin(profile.origin)
    settings = prompt_settings(profile, builder.SETTINGS)
    profile = replace(profile, origin=origin, settings=settings)
    try:
      return profile.validate()
    except ValueError as exc:
      print(f"Invalid settings: {exc}")


def save_and_preview(profile):
  show_preview(profile)
  save_profile(profile)
  print(f"Saved profiles/{profile.name}.json")
  name = shlex.quote(profile.name)
  print(f"Preview: python src/build.py --profile {name} --preview")
  print(f"Build:   python src/build.py --profile {name}")


def run_command(args):
  if args.command in (None, "list"):
    list_profiles()
    return
  if args.command == "rename":
    rename_profile(args.source, args.name)
    print(f"Renamed profile '{args.source}' to '{args.name}'.")
    return
  if args.command == "delete":
    delete_profile(args.name)
    print(f"Deleted profile '{args.name}'.")
    return

  names = sorted(path.stem for path in PROFILES_DIR.glob("*.json"))
  print("Saved profiles: " + (", ".join(names) or "none"))
  if args.command == "create":
    profile = create_profile()
  elif args.command == "copy":
    profile = copy_profile(args.source, args.name)
  else:
    profile = load_profile(args.name)
  save_and_preview(edit_profile(profile))


def create_parser():
  parser = argparse.ArgumentParser(description=__doc__)
  commands = parser.add_subparsers(dest="command")
  commands.add_parser("create", help="Create a placement profile interactively")
  edit = commands.add_parser("edit", help="Edit a placement profile")
  edit.add_argument("name", help="Profile name")
  copy = commands.add_parser("copy", help="Duplicate a profile and edit its new placement")
  copy.add_argument("source", help="Existing profile name")
  copy.add_argument("name", help="New profile name")
  rename = commands.add_parser("rename", help="Rename a profile, its snapshots, and project references")
  rename.add_argument("source", help="Existing profile name")
  rename.add_argument("name", help="New profile name")
  delete = commands.add_parser("delete", help="Delete an unused profile and its standalone snapshot")
  delete.add_argument("name", help="Profile name")
  commands.add_parser("list", help="List saved profiles")
  return parser


def main():
  parser = create_parser()
  args = parser.parse_args()
  try:
    run_command(args)
  except (EOFError, KeyboardInterrupt):
    print("\nCancelled.")
  except (ValueError, OSError) as exc:
    parser.error(str(exc))


if __name__ == "__main__":
  main()
