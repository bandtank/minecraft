"""Obsidian citadel design, independent of any placement profile."""
from .geometry import CastleGeometry
from .moat import FoundationAndMoat
from .walls import CurtainWalls
from .towers import CornerTowers
from .gatehouse import GatehouseAndBridge
from .keep import CentralKeep
from .courtyard import Courtyard

# Fields used by the interactive wizard, in display order.
SETTINGS = {
  "width": ("Width (coordinate span)", 80),
  "length": ("Length (coordinate span)", 80),
  "wall_height": ("Wall height", 16),
  "tower_height": ("Tower height", 80),
  "chunk_pad": ("Chunk padding", 18),
}


def values(profile):
  return {key: profile.settings.get(key, default) for key, (_, default) in SETTINGS.items()}


def validate(profile):
  unknown = set(profile.settings) - SETTINGS.keys()
  if unknown:
    raise ValueError(f"Unknown obsidian-citadel settings: {', '.join(sorted(unknown))}")
  s = values(profile)
  if any(type(value) is not int for value in s.values()):
    raise ValueError("Obsidian citadel settings must be integers.")
  if s["width"] < 80 or s["length"] < 80:
    raise ValueError("The citadel's fixed courtyard and keep require width and length of at least 80.")
  if s["wall_height"] < 10 or s["tower_height"] < s["wall_height"] + 6:
    raise ValueError("Walls must be at least 10 blocks high and towers at least 6 blocks taller.")
  if s["chunk_pad"] < 12:
    raise ValueError("Chunk padding must be at least 12 to include the moat and bridge.")


def bounds(profile):
  o, s = profile.origin, values(profile)
  return ((o.x - 12, o.y - 7, o.z - 12),
      (o.x + s["width"] + 12,
      o.y + max(s["tower_height"] + 2, s["wall_height"] + 6, 43),
      o.z + s["length"] + 12))


def build(mc, profile):
  o, s = profile.origin, values(profile)
  geo = CastleGeometry(o.x, o.y, o.z, s["width"], s["length"], s["wall_height"], s["tower_height"])
  pad = s["chunk_pad"]
  try:
    mc.forceload(geo.x1 - pad, geo.z1 - pad, geo.x2 + pad, geo.z2 + pad, enable=True)
    for section in (FoundationAndMoat, CurtainWalls, CornerTowers, GatehouseAndBridge, CentralKeep, Courtyard):
      section(mc, geo).build()
    print("Citadel build complete!")
  finally:
    mc.forceload(geo.x1 - pad, geo.z1 - pad, geo.x2 + pad, geo.z2 + pad, enable=False)
