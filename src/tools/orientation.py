"""Exact horizontal quarter-turns for build coordinates and block states."""
import nbtlib

from .rcon_helper import MinecraftBuilder

DIRECTIONS = ("north", "east", "south", "west")
BLOCK_DEFAULTS = {
  "command_block": {"facing": "north"},
  "chain_command_block": {"facing": "north"},
  "repeating_command_block": {"facing": "north"},
  "nether_portal": {"axis": "x"},
}


def rotate_point(point, origin, alpha, offset=(0, 0, 0)):
  x, y, z = point
  x, z = x - origin.x, z - origin.z
  x, z = ((x, z), (-z, x), (-x, -z), (z, -x))[int(alpha) // 90 % 4]
  return x + origin.x + offset[0], y + offset[1], z + origin.z + offset[2]


def rotate_bounds(bounds, origin, alpha, offset=(0, 0, 0)):
  low, high = bounds
  points = [rotate_point((x, y, z), origin, alpha, offset)
            for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
  return (tuple(min(point[i] for point in points) for i in range(3)),
          tuple(max(point[i] for point in points) for i in range(3)))


def plot_offset(bounds, origin, alpha):
  """Keep the plot's minimum X/Z fixed when changing its orientation."""
  low, _ = rotate_bounds(bounds, origin, alpha)
  return bounds[0][0] - low[0], 0, bounds[0][2] - low[2]


def placement_bounds(profile, alpha):
  from .build_settings import load_build

  bounds = load_build(profile.build).bounds(profile)
  return rotate_bounds(bounds, profile.origin, alpha, plot_offset(bounds, profile.origin, alpha))


def direction(value, turns):
  if value not in DIRECTIONS:
    return value
  return DIRECTIONS[(DIRECTIONS.index(value) + turns) % 4]


def rail_shape(value, turns):
  if value in ("north_south", "east_west"):
    return value if turns % 2 == 0 else "east_west" if value == "north_south" else "north_south"
  if value.startswith("ascending_"):
    return "ascending_" + direction(value.removeprefix("ascending_"), turns)
  if value in ("north_east", "north_west", "south_east", "south_west"):
    sides = {direction(side, turns) for side in value.split("_")}
    return "_".join(side for side in ("north", "south", "east", "west") if side in sides)
  return value


def rotate_properties(properties, turns):
  result = {}
  for key, value in properties.items():
    if key == "facing":
      value = direction(value, turns)
    elif key == "axis" and turns % 2 and value in ("x", "z"):
      value = "z" if value == "x" else "x"
    elif key == "rotation":
      value = str((int(value) + turns * 4) % 16)
    elif key == "orientation":
      value = "_".join(direction(part, turns) for part in value.split("_"))
    elif key == "shape":
      value = rail_shape(value, turns)
    result[direction(key, turns)] = value
  return result


def split_block_nbt(argument):
  start = argument.find("{")
  if start == -1:
    return argument, None, ""
  depth, quote, escaped = 0, None, False
  for index in range(start, len(argument)):
    character = argument[index]
    if quote:
      if escaped:
        escaped = False
      elif character == "\\":
        escaped = True
      elif character == quote:
        quote = None
      continue
    if character in ("'", '"'):
      quote = character
    elif character == "{":
      depth += 1
    elif character == "}":
      depth -= 1
      if depth == 0:
        return argument[:start], nbtlib.parse_nbt(argument[start:index + 1]), argument[index + 1:]
  raise ValueError("Unterminated block entity data in a build command.")


def rotate_block(argument, origin, alpha, offset=(0, 0, 0)):
  prefix, data, suffix = split_block_nbt(argument)
  state, separator, mode = prefix.partition(" ")
  block, bracket, properties = state.partition("[")
  values = dict(BLOCK_DEFAULTS.get(block.removeprefix("minecraft:"), {}))
  if bracket:
    values.update(item.split("=", 1) for item in properties.rstrip("]").split(",") if item)
  if values or bracket:
    rotated = rotate_properties(values, int(alpha) // 90 % 4)
    block += "[" + ",".join(f"{key}={value}" for key, value in rotated.items()) + "]"
  if data is not None:
    if "Command" in data:
      data["Command"] = nbtlib.String(rotate_command(str(data["Command"]), origin, alpha, offset))
    if all(key in data for key in ("x", "y", "z")):
      point = rotate_point(tuple(int(data[key]) for key in ("x", "y", "z")), origin, alpha, offset)
      data.update({key: nbtlib.Int(value) for key, value in zip(("x", "y", "z"), point)})
    block += data.snbt(compact=True)
  return block + (separator + mode if separator else "") + suffix


def coordinates(point):
  return " ".join(str(int(value)) if float(value).is_integer() else str(value) for value in point)


def rotate_summon(command, origin, alpha, offset=(0, 0, 0)):
  parts = command.split(maxsplit=5)
  point = rotate_point(tuple(map(float, parts[2:5])), origin, alpha, offset)
  data = nbtlib.parse_nbt(parts[5]) if len(parts) == 6 else nbtlib.Compound()
  rotation = data.get("Rotation", [0, 0])
  data["Rotation"] = nbtlib.List[nbtlib.Float]([float(rotation[0]) + alpha, float(rotation[1])])
  if "Motion" in data:
    motion = rotate_point(tuple(map(float, data["Motion"])), type(origin)(0, 0, 0), alpha)
    data["Motion"] = nbtlib.List[nbtlib.Double](motion)
  return f"summon {parts[1]} {coordinates(point)} {data.snbt(compact=True)}"


def rotate_clone(command, origin, alpha, offset=(0, 0, 0)):
  parts = command.split()
  first, second, target = (tuple(map(int, parts[start:start + 3])) for start in (1, 4, 7))
  low = tuple(min(a, b) for a, b in zip(first, second))
  high = tuple(max(a, b) for a, b in zip(first, second))
  destination_high = tuple(target[i] + high[i] - low[i] for i in range(3))
  source_box = rotate_bounds((low, high), origin, alpha, offset)
  target_box = rotate_bounds((target, destination_high), origin, alpha, offset)
  suffix = " ".join(parts[10:])
  return f"clone {coordinates(source_box[0])} {coordinates(source_box[1])} {coordinates(target_box[0])} {suffix}".rstrip()


def rotate_command(command, origin, alpha, offset=(0, 0, 0)):
  if alpha % 360 == 0:
    return command
  kind = command.split(" ", 1)[0]
  if kind == "setblock":
    _, x, y, z, block = command.split(" ", 4)
    point = rotate_point(tuple(map(int, (x, y, z))), origin, alpha, offset)
    return f"setblock {coordinates(point)} {rotate_block(block, origin, alpha, offset)}"
  if kind == "fill":
    parts = command.split(" ", 7)
    first, second = tuple(map(int, parts[1:4])), tuple(map(int, parts[4:7]))
    box = rotate_bounds((first, second), origin, alpha, offset)
    return f"fill {coordinates(box[0])} {coordinates(box[1])} {rotate_block(parts[7], origin, alpha, offset)}"
  if kind == "clone":
    return rotate_clone(command, origin, alpha, offset)
  if kind == "summon":
    return rotate_summon(command, origin, alpha, offset)
  if kind == "forceload":
    parts = command.split()
    x1, z1, x2, z2 = map(int, parts[2:6])
    box = rotate_bounds(((x1, 0, z1), (x2, 0, z2)), origin, alpha, offset)
    return f"forceload {parts[1]} {box[0][0]} {box[0][2]} {box[1][0]} {box[1][2]}"
  return command


class OrientedBuilder(MinecraftBuilder):
  """Reuse normal fill splitting while sending rotated commands to one connection."""

  def __init__(self, backend, origin, alpha, bounds=None):
    self.backend = backend
    self.origin = origin
    self.alpha = alpha
    self.offset = plot_offset(bounds, origin, alpha) if bounds is not None else (0, 0, 0)

  def cmd(self, command):
    return self.backend.cmd(rotate_command(command, self.origin, self.alpha, self.offset))
