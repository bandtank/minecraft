"""Create, edit, copy, rename, delete, and list projects with relative profile placements."""
import argparse
from copy import deepcopy
from dataclasses import asdict, replace
import json
import shlex

from tools.build_cli import prompt, show_project
from tools.build_settings import Origin, PROFILES_DIR, load_build, load_profile
from tools.project_settings import (
  PROJECTS_DIR, Offset, Placement, Project, load_project, project_path,
  resolve_project, save_project,
)
from tools.project_landscape import project_snapshot_dir, read_manifest, write_manifest
from tools.catalog import delete_project


def ask_choice(label, choices, default):
  while True:
    answer = prompt(label, default).lower()
    answer = {"y": "yes", "n": "no"}.get(answer, answer)
    if answer in choices:
      return answer
    print("Choose " + ", ".join(choices) + ".")


def prompt_coordinates(label, coordinates, kind):
  print(label)
  x = prompt("X", coordinates.x, int)
  y = prompt("Y", coordinates.y, int)
  z = prompt("Z", coordinates.z, int)
  return kind(x, y, z)


def show_profile_size(profile):
  low, high = load_build(profile.build).bounds(profile)
  size = tuple(high[i] - low[i] + 1 for i in range(3))
  origin = (profile.origin.x, profile.origin.y, profile.origin.z)
  relative = [tuple(point[i] - origin[i] for i in range(3)) for point in (low, high)]
  print(f"Build: {profile.build}")
  print(f"Size (including landscaping): X={size[0]}, Y={size[1]}, Z={size[2]} blocks")
  print("Bounds relative to placement origin (before rotation): " + ", ".join(
    f"{axis}={relative[0][i]} to {relative[1][i]}" for i, axis in enumerate(("X", "Y", "Z"))
  ))
  print("Alpha 90 or 270 swaps the X and Z dimensions.")


def select_profile(current=None):
  names = sorted(path.stem for path in PROFILES_DIR.glob("*.json"))
  if not names:
    raise ValueError("Create a profile with python src/profiles.py create first.")
  print("Available profiles:")
  for number, name in enumerate(names, 1):
    print(f"  {number}. {name}")
  default = names.index(current) + 1 if current in names else 1 if len(names) == 1 else None
  while True:
    number = prompt("Source profile number", default, int)
    if 1 <= number <= len(names):
      return names[number - 1]
    print(f"Choose a number from 1 to {len(names)}.")


def prompt_placement(existing=None):
  source = select_profile(existing.profile if existing else None)
  show_profile_size(load_profile(source))
  name = prompt("Placement name", existing.name if existing else source)
  offset = prompt_coordinates(
    "Offset from the project's grid origin (+X, +Y, +Z)",
    existing.offset if existing else Offset(), Offset,
  )
  alpha = prompt("Alpha (clockwise degrees: 0, 90, 180, 270)", existing.alpha if existing else 0, int)
  return Placement(name, source, offset, alpha).validate()


def edit_placements(placements):
  result = []
  for placement in placements:
    print(f"Placement: {placement.name} | Profile: {placement.profile}")
    action = ask_choice("Keep, edit, or remove", ("keep", "edit", "remove"), "keep")
    if action == "remove":
      continue
    result.append(prompt_placement(placement) if action == "edit" else placement)
  return result


def add_placements(placements):
  result = list(placements)
  while not result or ask_choice("Add another placement?", ("yes", "no"), "no") == "yes":
    placement = prompt_placement()
    if any(item.name == placement.name for item in result):
      print(f"Placement '{placement.name}' already exists. Give this placement another name.")
      continue
    result.append(placement)
  return result


def edit_project(project):
  print(f"Project: {project.name}")
  origin = prompt_coordinates("Project world origin (minimum X/Z grid anchor)", project.origin, Origin)
  placements = add_placements(edit_placements(project.placements))
  return Project(project.name, origin, placements).validate()


def create_project():
  name = prompt("Project name")
  if project_path(name).exists():
    raise ValueError(f"Project '{name}' already exists. Use python src/projects.py edit {shlex.quote(name)}.")
  return edit_project(Project(name))


def copy_project(source, name):
  if project_path(name).exists():
    raise ValueError(f"Project '{name}' already exists. Choose a new name for the copy.")
  project = deepcopy(load_project(source))
  origin = prompt_coordinates("New project world origin", project.origin, Origin)
  return replace(project, name=name, origin=origin)


def rename_project(source, name):
  project = replace(load_project(source), name=name).validate()
  destination = project_path(name)
  if source == name:
    return
  old_snapshots = project_snapshot_dir(source)
  new_snapshots = project_snapshot_dir(name)
  if destination.exists() or new_snapshots.exists():
    raise ValueError(f"Project or snapshots named '{name}' already exist.")
  manifest = read_manifest(source) if (old_snapshots / "manifest.json").exists() else None
  destination.write_text(json.dumps(asdict(project), indent=2, ensure_ascii=False) + "\n")
  if old_snapshots.exists():
    old_snapshots.rename(new_snapshots)
  if manifest is not None:
    manifest["project"]["name"] = name
    write_manifest(name, manifest)
  project_path(source).unlink()


def list_projects():
  print(f"{'PROJECT':24} | {'X':>10} | {'Y':>7} | {'Z':>10} | {'PLACEMENTS':>10}")
  print("-+-".join("-" * width for width in (24, 10, 7, 10, 10)))
  for path in sorted(PROJECTS_DIR.glob("*.json")):
    project = load_project(path.stem)
    name = project.name if len(project.name) <= 24 else project.name[:21] + "..."
    o = project.origin
    print(f"{name:24} | {o.x:10} | {o.y:7} | {o.z:10} | {len(project.placements):10}")


def run_command(args):
  if args.command in (None, "list"):
    list_projects()
    return
  if args.command == "rename":
    rename_project(args.source, args.name)
    print(f"Renamed project '{args.source}' to '{args.name}'.")
    return
  if args.command == "delete":
    delete_project(args.name)
    print(f"Deleted project '{args.name}'.")
    return
  if args.command == "create":
    project = create_project()
  elif args.command == "copy":
    project = copy_project(args.source, args.name)
  else:
    project = edit_project(load_project(args.name))
  show_project(project, resolve_project(project))
  save_project(project)
  print(f"Saved projects/{project.name}.json")
  print(f"Preview: python src/build.py --project {shlex.quote(project.name)} --preview")


def create_parser():
  parser = argparse.ArgumentParser(description=__doc__)
  commands = parser.add_subparsers(dest="command")
  commands.add_parser("create", help="Create a project interactively")
  commands.add_parser("list", help="List saved projects")
  edit = commands.add_parser("edit", help="Edit a project interactively")
  edit.add_argument("name", help="Project name")
  copy = commands.add_parser("copy", help="Copy a layout and choose a new world origin")
  copy.add_argument("source", help="Existing project name")
  copy.add_argument("name", help="New project name")
  rename = commands.add_parser("rename", help="Rename a project and move its landscape snapshots")
  rename.add_argument("source", help="Existing project name")
  rename.add_argument("name", help="New project name")
  delete = commands.add_parser("delete", help="Delete a project definition and its snapshots")
  delete.add_argument("name", help="Project name")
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
