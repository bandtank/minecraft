"""Separate original-landscape snapshots for every placement in a project."""
from dataclasses import asdict
import json
from uuid import uuid4

from . import landscape
from .build_settings import check_name
from .orientation import placement_bounds
from .plot_snapshot import read_snapshot


def project_snapshot_dir(name):
  return landscape.SNAPSHOT_DIR / "projects" / check_name(name)


def placement_snapshot_path(project_name, placement_name):
  return project_snapshot_dir(project_name) / f"{check_name(placement_name)}.json.gz"


def manifest_path(name):
  return project_snapshot_dir(name) / "manifest.json"


def read_manifest(name):
  path = manifest_path(name)
  try:
    manifest = json.loads(path.read_text())
  except FileNotFoundError:
    raise ValueError(f"No original landscape snapshots exist for project '{name}'.") from None
  if manifest.get("version") != 1 or manifest.get("project", {}).get("name") != name:
    raise ValueError("Invalid project snapshot manifest.")
  return manifest


def ensure_project_originals(mc, project, placements):
  path = manifest_path(project.name)
  generation = None
  if path.exists():
    _, originals = load_project_originals(project.name)
    for name, original, _ in reversed(originals):
      print(f"Restoring previous placement: {name}")
      landscape.restore_original(mc, original)
    generation = uuid4().hex
  snapshots = []
  records = []
  # Capture every plot before the first component changes the world, including overlaps.
  for placement, profile in placements:
    bounds = placement_bounds(profile, placement.alpha)
    filename = f"{placement.name}.json.gz"
    if generation:
      filename = f"{generation}/{placement.name}.json.gz"
    original = landscape.ensure_original(
      mc, profile, bounds, path=project_snapshot_dir(project.name) / filename,
    )
    snapshots.append(original)
    records.append({"name": placement.name, "snapshot_id": original["id"], "file": filename})
  manifest = {"version": 1, "project": asdict(project), "placements": records}
  write_manifest(project.name, manifest)
  return snapshots


def write_manifest(name, manifest):
  path = manifest_path(name)
  path.parent.mkdir(parents=True, exist_ok=True)
  temporary = path.with_suffix(".tmp")
  temporary.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
  temporary.replace(path)


def load_project_originals(name):
  manifest = read_manifest(name)
  records = []
  seen = set()
  for item in manifest["placements"]:
    placement = check_name(item["name"])
    if placement in seen:
      raise ValueError("Duplicate placement in project snapshot manifest.")
    seen.add(placement)
    path = project_snapshot_dir(name) / item.get("file", f"{placement}.json.gz")
    original = read_snapshot(path)
    if original["id"] != item["snapshot_id"]:
      raise ValueError(f"Snapshot for placement '{placement}' does not match the saved project.")
    records.append((placement, original, path))
  if not records:
    raise ValueError("The project has no original landscape snapshots.")
  return manifest, records
