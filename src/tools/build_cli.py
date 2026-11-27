"""Shared console prompts and build previews."""
from .build_settings import load_build


def show_preview(profile):
  builder = load_build(profile.build)
  print(f"Profile: {profile.name} | Build: {profile.build}")
  print(f"Origin: X={profile.origin.x}, Y={profile.origin.y}, Z={profile.origin.z}")
  for name, value in profile.settings.items():
    print(f"{name}: {value}")
  low, high = builder.bounds(profile)
  print(f"Build bounds (inclusive): {low} through {high}")


def prompt(label, default=None, convert=str):
  while True:
    suffix = f" [{default}]" if default is not None else ""
    value = input(f"{label}{suffix}: ").strip()
    if not value and default is None:
      print("A value is required.")
      continue
    try:
      return convert(value) if value else default
    except ValueError:
      print("Enter a whole number." if convert is int else "Enter a valid value.")


def show_project(project, placements):
  from .project_settings import project_bounds

  print(f"Project: {project.name}")
  o = project.origin
  print(f"Grid origin: X={o.x}, Y={o.y}, Z={o.z}")
  widths = (24, 24, 7, 7, 7, 7, 10, 7, 10)
  headers = ("PLACEMENT", "PROFILE", "DX", "DY", "DZ", "ALPHA", "X", "Y", "Z")
  rows = [headers]
  for placement, profile in placements:
    offset, world = placement.offset, profile.origin
    rows.append((placement.name, placement.profile, str(offset.x), str(offset.y), str(offset.z), str(placement.alpha),
                 str(world.x), str(world.y), str(world.z)))
  for index, row in enumerate(rows):
    cells = []
    for column, (value, width) in enumerate(zip(row, widths)):
      if len(value) > width:
        value = value[:width - 3] + "..."
      cells.append(value.ljust(width) if column < 2 else value.rjust(width))
    print(" | ".join(cells))
    if index == 0:
      print("-+-".join("-" * width for width in widths))
  low, high = project_bounds(placements)
  print(f"Overall build bounds (inclusive): {low} through {high}")
