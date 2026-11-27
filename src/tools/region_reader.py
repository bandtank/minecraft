"""Read modern Java Edition block states from saved Anvil chunks."""
import gzip
from io import BytesIO
from pathlib import Path
import struct
import zlib

import nbtlib


class RegionReader:

  def __init__(self, world_dir):
    world_dir = Path(world_dir)
    modern = world_dir / "dimensions" / "minecraft" / "overworld" / "region"
    self.region_dir = modern if modern.is_dir() else world_dir / "region"

  def read_chunk(self, x, z):
    path = self.region_dir / f"r.{x // 32}.{z // 32}.mca"
    with path.open("rb") as stream:
      stream.seek(4 * ((x % 32) + 32 * (z % 32)))
      location = stream.read(4)
      if len(location) != 4:
        raise ValueError(f"Incomplete region header: {path}")
      sector = int.from_bytes(location[:3], "big")
      if sector < 2 or not location[3]:
        raise ValueError(f"Chunk {x}, {z} is not saved. Load it and flush world saving first.")
      stream.seek(sector * 4096)
      header = stream.read(5)
      if len(header) != 5:
        raise ValueError(f"Incomplete chunk header: {x}, {z}")
      length, compression = struct.unpack(">IB", header)
      if not 1 <= length <= location[3] * 4096 - 4:
        raise ValueError(f"Invalid chunk length: {x}, {z}")
      payload = stream.read(length - 1)
      if len(payload) != length - 1:
        raise ValueError(f"Incomplete chunk: {x}, {z}")
    if compression & 128:
      payload = (self.region_dir / f"c.{x}.{z}.mcc").read_bytes()
    compression &= 127
    if compression == 1:
      payload = gzip.decompress(payload)
    elif compression == 2:
      payload = zlib.decompress(payload)
    elif compression != 3:
      raise ValueError(f"Unsupported region compression {compression}; use gzip, deflate, or none.")
    chunk = nbtlib.File.parse(BytesIO(payload))
    if "sections" not in chunk:
      raise ValueError("Targeted snapshots require the Java 1.18+ chunk format.")
    if int(chunk["xPos"]) != x or int(chunk["zPos"]) != z:
      raise ValueError(f"Chunk coordinates do not match {x}, {z}.")
    if str(chunk.get("Status", "")) not in ("full", "minecraft:full"):
      raise ValueError(f"Chunk {x}, {z} has not finished generating.")
    return chunk


def block_state(entry):
  if isinstance(entry, str):
    return str(entry)
  if not isinstance(entry, dict):
    raise ValueError(f"Unsupported block-state entry: {entry!r}")
  name = entry.get("Name", entry.get("id", entry.get("")))
  if not isinstance(name, str) or not name:
    raise ValueError(f"Block-state entry has no block ID: {entry!r}")
  name = str(name)
  properties = entry.get("Properties", entry.get("properties", {}))
  if not properties:
    return name
  values = ",".join(f"{key}={value}" for key, value in sorted(properties.items()))
  return f"{name}[{values}]"


class Section:

  def __init__(self, section):
    states = section.get("block_states", {})
    entries = states.get("palette", [])
    self.palette = [block_state(entry) for entry in entries]
    self.palette_format = "id" if any(isinstance(entry, str) or "Name" not in entry for entry in entries) else "Name"
    self.data = states.get("data", [])
    if not self.palette:
      if len(self.data):
        raise ValueError("Section has block data without a palette.")
      self.palette = ["minecraft:air"]
    self.bits = max(4, (len(self.palette) - 1).bit_length())
    self.per_long = 64 // self.bits
    if len(self.palette) > 1 and len(self.data) != (4096 + self.per_long - 1) // self.per_long:
      raise ValueError("Invalid section block-state data length.")

  def state(self, x, y, z):
    if len(self.palette) == 1:
      return self.palette[0]
    index = (y & 15) * 256 + (z & 15) * 16 + (x & 15)
    packed = int(self.data[index // self.per_long]) & ((1 << 64) - 1)
    value = (packed >> ((index % self.per_long) * self.bits)) & ((1 << self.bits) - 1)
    if value >= len(self.palette):
      raise ValueError("Block-state palette index is out of range.")
    return self.palette[value]
