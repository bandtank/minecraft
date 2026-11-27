"""Compressed, plot-sized landscape snapshots and grouped restoration commands."""
from array import array
from datetime import datetime, timezone
import gzip
import itertools
import json
import re
from pathlib import Path
import uuid

import nbtlib

from .region_reader import RegionReader, Section


def volume(bounds):
  low, high = bounds
  return (high[0] - low[0] + 1) * (high[1] - low[1] + 1) * (high[2] - low[2] + 1)


def block_index(point, bounds):
  low, high = bounds
  x, y, z = (point[i] - low[i] for i in range(3))
  width, depth = high[0] - low[0] + 1, high[2] - low[2] + 1
  return (y * depth + z) * width + x


def inside(point, bounds):
  return all(bounds[0][i] <= point[i] <= bounds[1][i] for i in range(3))


def capture(world_dir, bounds):
  low, high = bounds
  reader = RegionReader(world_dir)
  palette = ["minecraft:air"]
  palette_ids = {palette[0]: 0}
  blocks = array("I", [0]) * volume(bounds)
  entities = []
  data_version = 0
  palette_format = "Name"
  for cx in range(low[0] // 16, high[0] // 16 + 1):
    for cz in range(low[2] // 16, high[2] // 16 + 1):
      chunk = reader.read_chunk(cx, cz)
      data_version = max(data_version, int(chunk["DataVersion"]))
      sections = {int(section["Y"]): Section(section) for section in chunk["sections"]}
      if any(section.palette_format == "id" for section in sections.values()):
        palette_format = "id"
      for y in range(low[1], high[1] + 1):
        section = sections.get(y // 16)
        if section is None:
          continue
        for z in range(max(low[2], cz * 16), min(high[2], cz * 16 + 15) + 1):
          for x in range(max(low[0], cx * 16), min(high[0], cx * 16 + 15) + 1):
            state = section.state(x, y, z)
            if state not in palette_ids:
              palette_ids[state] = len(palette)
              palette.append(state)
            blocks[block_index((x, y, z), bounds)] = palette_ids[state]
      for entity in chunk.get("block_entities", []):
        position = tuple(int(entity[key]) for key in ("x", "y", "z"))
        if inside(position, bounds):
          entities.append({"position": position, "nbt": entity.snbt(compact=True)})
  runs = [[int(value), sum(1 for _ in group)] for value, group in itertools.groupby(blocks)]
  return {
    "version": 1,
    "data_version": data_version,
    "palette_format": palette_format,
    "id": uuid.uuid4().hex,
    "created_at": datetime.now(timezone.utc).isoformat(),
    "world": str(Path(world_dir).resolve()),
    "bounds": bounds,
    "palette": palette,
    "runs": runs,
    "block_entities": entities,
  }


def decode(snapshot):
  if snapshot.get("version") != 1:
    raise ValueError("Unsupported landscape snapshot version.")
  if not re.fullmatch(r"[0-9a-f]{32}", snapshot.get("id", "")):
    raise ValueError("Invalid snapshot identifier.")
  bounds = snapshot["bounds"]
  if len(bounds) != 2 or any(len(point) != 3 for point in bounds):
    raise ValueError("Invalid snapshot bounds.")
  if any(type(value) is not int for point in bounds for value in point):
    raise ValueError("Snapshot coordinates must be integers.")
  if any(a > b for a, b in zip(*bounds)):
    raise ValueError("Snapshot bounds are reversed.")
  count = volume(bounds)
  blocks = array("I")
  palette = snapshot["palette"]
  for index, length in snapshot["runs"]:
    if type(index) is not int or not 0 <= index < len(palette):
      raise ValueError("Invalid snapshot palette index.")
    if type(length) is not int or length < 1 or len(blocks) + length > count:
      raise ValueError("Invalid snapshot run length.")
    blocks.extend(array("I", [index]) * length)
  if len(blocks) != count:
    raise ValueError("Snapshot does not contain every block in its bounds.")
  for entity in snapshot["block_entities"]:
    if not inside(entity["position"], bounds):
      raise ValueError("Block entity is outside the snapshot bounds.")
    if not isinstance(nbtlib.parse_nbt(entity["nbt"]), nbtlib.Compound):
      raise ValueError("Invalid block entity data.")
  return blocks


def write_snapshot(path, snapshot):
  decode(snapshot)
  path = Path(path)
  path.parent.mkdir(parents=True, exist_ok=True)
  temporary = path.with_name(path.name + ".tmp")
  temporary.touch(mode=0o600, exist_ok=True)
  temporary.chmod(0o600)
  with gzip.open(temporary, "wt", encoding="utf-8") as stream:
    json.dump(snapshot, stream, separators=(",", ":"))
  temporary.replace(path)


def read_snapshot(path):
  with gzip.open(path, "rt", encoding="utf-8") as stream:
    snapshot = json.load(stream)
  decode(snapshot)
  return snapshot



def tag_summon(command, tag):
  parts = command.split(maxsplit=5)
  if len(parts) < 5:
    raise ValueError("Build summons must specify an explicit position.")
  nbt = nbtlib.parse_nbt(parts[5]) if len(parts) == 6 else nbtlib.Compound()
  tags = list(nbt.get("Tags", []))
  tags.append(nbtlib.String(tag))
  nbt["Tags"] = nbtlib.List[nbtlib.String](tags)
  return " ".join(parts[:5]) + " " + nbt.snbt(compact=True)
