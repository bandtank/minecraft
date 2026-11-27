"""Stepped spruce roof, cream gables, and a brick chimney."""
from .geometry import CHIMNEY_TOP, LENGTH, ROOF_BASE, ROOF_TOP, WIDTH


def build_roof(site):
  # Infill the gables before placing the overhanging stair slopes.
  for rise in range(5):
    for z in (0, LENGTH - 1):
      site.fill(rise, ROOF_BASE + rise, z,
                WIDTH - 1 - rise, ROOF_BASE + rise, z, "calcite")
  for rise in range(5):
    y = ROOF_BASE + rise
    site.fill(-1 + rise, y, -1, -1 + rise, y, LENGTH,
              "spruce_stairs[facing=east,half=bottom,shape=straight]")
    site.fill(WIDTH - rise, y, -1, WIDTH - rise, y, LENGTH,
              "spruce_stairs[facing=west,half=bottom,shape=straight]")
  site.fill(4, ROOF_TOP, -1, 4, ROOF_TOP, LENGTH, "spruce_slab[type=bottom]")
  # A central timber emphasizes the front gable without filling the attic.
  site.fill(4, ROOF_BASE, 0, 4, ROOF_TOP - 1, 0, "dark_oak_log[axis=y]")


def build_chimney(site):
  # Campfires give visible smoke and a hearth without spreading fire.
  site.fill(5, 1, 8, 7, 3, 9, "bricks")
  site.fill(6, 1, 8, 6, 2, 8, "air")
  site.block(6, 1, 8, "campfire[facing=north,lit=true,signal_fire=false]")
  site.block(6, 1, 7, "iron_bars[east=true,west=true]")
  site.fill(6, 4, 8, 6, CHIMNEY_TOP - 2, 8, "bricks")
  site.block(6, CHIMNEY_TOP - 1, 8, "campfire[facing=north,lit=true,signal_fire=false]")
  site.block(6, CHIMNEY_TOP, 8, "iron_trapdoor[facing=north,half=top,open=false]")
