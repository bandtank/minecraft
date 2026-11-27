"""Rename profiles while preserving their project references and landscapes."""
import json
from dataclasses import replace

from . import landscape, project_settings
from .build_settings import load_profile, profile_path, save_profile
from .plot_snapshot import read_snapshot, write_snapshot


def reference_updates(source, name):
  paths = list(project_settings.PROJECTS_DIR.glob("*.json"))
  paths.extend((landscape.SNAPSHOT_DIR / "projects").glob("*/manifest.json"))
  updates = []
  for path in paths:
    data = json.loads(path.read_text())
    project = data.get("project", data)
    changed = False
    for placement in project.get("placements", []):
      if placement.get("profile") == source:
        placement["profile"] = name
        changed = True
    if changed:
      updates.append((path, data))
  return updates


def rename_profile(source, name):
  profile = replace(load_profile(source), name=name).validate()
  destination = profile_path(name)
  if source == name:
    return
  old_snapshot = landscape.snapshot_path(source)
  new_snapshot = landscape.snapshot_path(name)
  if destination.exists() or new_snapshot.exists():
    raise ValueError(f"Profile or snapshot named '{name}' already exists.")
  updates = reference_updates(source, name)
  snapshot = read_snapshot(old_snapshot) if old_snapshot.exists() else None
  save_profile(profile)
  if snapshot is not None:
    snapshot["profile"]["name"] = name
    write_snapshot(new_snapshot, snapshot)
    old_snapshot.unlink()
  for path, data in updates:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    temporary.replace(path)
  profile_path(source).unlink()
