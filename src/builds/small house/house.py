"""Cream walls, dark timber trim, windows, and two usable entrances."""
from .geometry import LENGTH, WALL_TOP, WIDTH


def build_shell(site):
  site.fill(0, -1, 0, WIDTH - 1, -1, LENGTH - 1, "stone_bricks")
  site.fill(0, 0, 0, WIDTH - 1, 0, LENGTH - 1, "spruce_planks")
  for x in (0, WIDTH - 1):
    site.fill(x, 1, 0, x, WALL_TOP, LENGTH - 1, "calcite")
  for z in (0, LENGTH - 1):
    site.fill(1, 1, z, WIDTH - 2, WALL_TOP, z, "calcite")
  for x in (0, WIDTH - 1):
    for z in (0, LENGTH - 1):
      site.fill(x, 1, z, x, WALL_TOP, z, "stripped_dark_oak_log[axis=y]")
    site.fill(x, WALL_TOP, 1, x, WALL_TOP, LENGTH - 2, "dark_oak_log[axis=z]")
  for z in (0, LENGTH - 1):
    site.fill(1, WALL_TOP, z, WIDTH - 2, WALL_TOP, z, "dark_oak_log[axis=x]")


def build_windows(site):
  for z in (0, LENGTH - 1):
    for x in (1, 6):
      site.fill(x, 2, z, x + 1, 3, z, "glass_pane[east=true,west=true]")
    outside = -1 if z == 0 else LENGTH
    facing = "north" if z == 0 else "south"
    for x in (1, 6):
      site.fill(x, 1, outside, x + 1, 1, outside, "spruce_slab[type=top]")
    for x in (0, WIDTH - 1):
      site.fill(x, 2, outside, x, 3, outside,
                f"dark_oak_trapdoor[facing={facing},open=true,half=bottom]")
  for x in (0, WIDTH - 1):
    site.fill(x, 2, 4, x, 3, 6, "glass_pane[north=true,south=true]")


def place_door(site, z, facing, hinge):
  for half, y in (("lower", 1), ("upper", 2)):
    site.block(4, y, z,
               f"dark_oak_door[facing={facing},half={half},hinge={hinge},open=false,powered=false]")


def build_entrances(site):
  place_door(site, 0, "north", "left")
  place_door(site, LENGTH - 1, "south", "right")
  site.fill(3, 0, -1, 5, 0, -1, "stone_brick_slab[type=bottom]")
  site.fill(3, 0, LENGTH, 5, 0, LENGTH, "stone_brick_slab[type=bottom]")
  for z in (-1, LENGTH):
    for x in (3, 5):
      site.fill(x, 1, z, x, 3, z, "dark_oak_fence")
  site.fill(3, 4, -2, 5, 4, -1, "dark_oak_slab[type=bottom]")
  site.fill(3, 4, LENGTH, 5, 4, LENGTH + 1, "dark_oak_slab[type=bottom]")
  site.block(4, 3, -2, "lantern[hanging=true]")
  site.block(4, 3, LENGTH + 1, "lantern[hanging=true]")
