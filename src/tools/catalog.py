"""Remove saved definitions and their snapshots without changing the world."""
import json
import shutil

from . import build_settings, landscape, project_settings
from .project_landscape import project_snapshot_dir


def delete_project(name):
  path = project_settings.project_path(name)
  snapshots = project_snapshot_dir(name)
  if not path.is_file() and not snapshots.exists():
    raise ValueError(f"Project '{name}' not found.")
  if snapshots.exists():
    shutil.rmtree(snapshots)
  path.unlink(missing_ok=True)


def delete_profile(name):
  path = build_settings.profile_path(name)
  snapshot = landscape.snapshot_path(name)
  if not path.is_file() and not snapshot.exists():
    raise ValueError(f"Profile '{name}' not found.")
  references = []
  for project in sorted(project_settings.PROJECTS_DIR.glob("*.json")):
    data = json.loads(project.read_text())
    if any(item.get("profile") == name for item in data.get("placements", [])):
      references.append(project.stem)
  if references:
    raise ValueError("Profile is used by projects: " + ", ".join(references)
                     + ". Remove those placements or delete the projects first.")
  snapshot.unlink(missing_ok=True)
  path.unlink(missing_ok=True)


def delete_build(name):
  path = build_settings.BUILDS_DIR / build_settings.check_name(name)
  if not (path / "builder.py").is_file():
    raise ValueError(f"Build '{name}' not found.")
  references = []
  for profile in sorted(build_settings.PROFILES_DIR.glob("*.json")):
    if json.loads(profile.read_text()).get("build") == name:
      references.append(profile.stem)
  if references:
    raise ValueError("Build is used by profiles: " + ", ".join(references)
                     + ". Delete those profiles or change their build first.")
  shutil.rmtree(path)
