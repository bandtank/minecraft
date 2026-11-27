"""Projects combine configured profiles using relative grid coordinates."""
from copy import deepcopy
from dataclasses import asdict, dataclass, field, replace
import json
import math

from .build_settings import Origin, check_name, load_profile
from .environment import ROOT

PROJECTS_DIR = ROOT / "projects"


@dataclass
class Offset:
  x: int = 0
  y: int = 0
  z: int = 0


@dataclass
class Placement:
  name: str
  profile: str
  offset: Offset = field(default_factory=Offset)
  alpha: int = 0

  def validate(self):
    check_name(self.name)
    check_name(self.profile)
    if not isinstance(self.offset, Offset):
      raise ValueError("A placement needs an X/Y/Z offset.")
    if any(type(value) is not int for value in vars(self.offset).values()):
      raise ValueError("Placement offsets must be integers.")
    if type(self.alpha) not in (int, float) or (isinstance(self.alpha, float) and not math.isfinite(self.alpha)) or self.alpha % 90:
      raise ValueError("Alpha must be a multiple of 90 degrees.")
    self.alpha = int(self.alpha) % 360
    return self


def resolve_placement(placement, origin):
  placement.validate()
  source = load_profile(placement.profile)
  offset = placement.offset
  world_origin = Origin(origin.x + offset.x, origin.y + offset.y, origin.z + offset.z)
  resolved = replace(source, name=placement.name, origin=world_origin, settings=deepcopy(source.settings))
  return resolved.validate()


@dataclass
class Project:
  name: str
  origin: Origin = field(default_factory=Origin)
  placements: list[Placement] = field(default_factory=list)

  def validate(self):
    check_name(self.name)
    if not isinstance(self.origin, Origin):
      raise ValueError("A project needs an X/Y/Z world origin.")
    if any(type(value) is not int for value in vars(self.origin).values()):
      raise ValueError("Project coordinates must be integers.")
    if not self.placements:
      raise ValueError("Add at least one placement to the project.")
    names = set()
    for placement in self.placements:
      placement.validate()
      if placement.name in names:
        raise ValueError(f"Placement '{placement.name}' appears more than once. Give each placement its own name.")
      names.add(placement.name)
    return self


def project_path(name):
  return PROJECTS_DIR / f"{check_name(name)}.json"


def load_project(name):
  try:
    data = json.loads(project_path(name).read_text())
    placements = [Placement(**{**item, "offset": Offset(**item.get("offset", {}))})
                  for item in data["placements"]]
    project = Project(**{**data, "origin": Origin(**data["origin"]), "placements": placements})
  except FileNotFoundError:
    raise ValueError(f"Project '{name}' not found. Run python src/projects.py create to create it.") from None
  except (KeyError, TypeError, json.JSONDecodeError) as exc:
    raise ValueError(f"Invalid project '{name}': {exc}") from None
  if project.name != name:
    raise ValueError("Project name must match its filename.")
  return project.validate()


def resolve_project(project):
  project.validate()
  return [(placement, resolve_placement(placement, project.origin)) for placement in project.placements]


def save_project(project):
  resolve_project(project)
  path = project_path(project.name)
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(json.dumps(asdict(project), indent=2, ensure_ascii=False) + "\n")
  return path


def project_bounds(placements):
  from .orientation import placement_bounds

  bounds = [placement_bounds(profile, placement.alpha)
            for placement, profile in placements]
  low = tuple(min(box[0][axis] for box in bounds) for axis in range(3))
  high = tuple(max(box[1][axis] for box in bounds) for axis in range(3))
  return low, high
