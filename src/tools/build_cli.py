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
