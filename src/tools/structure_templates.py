"""Turn a plot snapshot into bounded vanilla structure templates."""
import itertools
import re
import shutil

import nbtlib

from .plot_snapshot import block_index, decode

TILE_SIZE = 32
NAMESPACE = "world_tools"


def palette_entry(state, name_key="Name"):
  name, separator, properties = state.partition("[")
  entry = nbtlib.Compound({name_key: nbtlib.String(name)})
  if separator:
    if not properties.endswith("]"):
      raise ValueError(f"Invalid block state: {state}")
    values = dict(item.split("=", 1) for item in properties[:-1].split(","))
    properties_key = "properties" if name_key == "id" else "Properties"
    entry[properties_key] = nbtlib.Compound({key: nbtlib.String(value) for key, value in values.items()})
  return entry


def template_tiles(snapshot):
  blocks = decode(snapshot)
  low, high = snapshot["bounds"]
  name_key = snapshot.get("palette_format", "Name")
  palette = nbtlib.List[nbtlib.Compound]([palette_entry(state, name_key) for state in snapshot["palette"]])
  entities = {tuple(entity["position"]): nbtlib.parse_nbt(entity["nbt"])
              for entity in snapshot["block_entities"]}
  for x in range(low[0], high[0] + 1, TILE_SIZE):
    for y in range(low[1], high[1] + 1, TILE_SIZE):
      for z in range(low[2], high[2] + 1, TILE_SIZE):
        origin = (x, y, z)
        sizes = tuple(min(TILE_SIZE, high[i] - origin[i] + 1) for i in range(3))
        records = nbtlib.List[nbtlib.Compound]()
        for dx, dy, dz in itertools.product(*(range(size) for size in sizes)):
          position = (x + dx, y + dy, z + dz)
          record = nbtlib.Compound({
            "pos": nbtlib.List[nbtlib.Int]([dx, dy, dz]),
            "state": nbtlib.Int(blocks[block_index(position, snapshot["bounds"])]),
          })
          if position in entities:
            data = nbtlib.Compound(entities[position])
            for key in ("x", "y", "z", "keepPacked"):
              data.pop(key, None)
            record["nbt"] = data
          records.append(record)
        template = nbtlib.File({
          "DataVersion": nbtlib.Int(snapshot["data_version"]),
          "size": nbtlib.List[nbtlib.Int](sizes),
          "palette": palette,
          "blocks": records,
          "entities": nbtlib.List[nbtlib.Compound](),
        })
        name = f"tile_{(x - low[0]) // TILE_SIZE}_{(y - low[1]) // TILE_SIZE}_{(z - low[2]) // TILE_SIZE}"
        yield name, origin, template


def template_directory(world_dir, snapshot_id):
  if not re.fullmatch(r"[0-9a-f]{32}", snapshot_id):
    raise ValueError("Invalid snapshot identifier.")
  modern = (world_dir / "dimensions" / "minecraft" / "overworld").is_dir()
  folder = "structure" if modern else "structures"
  return world_dir / "generated" / NAMESPACE / folder / snapshot_id


def install_templates(snapshot, world_dir):
  destination = template_directory(world_dir, snapshot["id"])
  destination.mkdir(parents=True, exist_ok=True)
  placed = []
  for name, origin, template in template_tiles(snapshot):
    template.save(destination / f"{name}.nbt", gzipped=True)
    placed.append({"template": f"{NAMESPACE}:{snapshot['id']}/{name}", "origin": origin})
  return placed


def remove_templates(world_dir, snapshot_id):
  destination = template_directory(world_dir, snapshot_id)
  if destination.is_dir():
    shutil.rmtree(destination)
