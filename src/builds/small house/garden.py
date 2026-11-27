"""A level lawn, edged paths, persistent hedges, flowers, and lantern posts."""
from .geometry import CHIMNEY_TOP, LENGTH, WIDTH


def prepare_plot(site):
  m = site.margin
  site.fill(-m, 0, -m, WIDTH - 1 + m, CHIMNEY_TOP, LENGTH - 1 + m, "air")
  site.fill(-m, -2, -m, WIDTH - 1 + m, -2, LENGTH - 1 + m, "dirt")
  site.fill(-m, -1, -m, WIDTH - 1 + m, -1, LENGTH - 1 + m, "grass_block")


def build_paths(site):
  m = site.margin
  site.fill(3, -1, -m, 5, -1, -2, "stone_bricks")
  site.fill(3, -1, LENGTH + 1, 5, -1, LENGTH - 1 + m, "stone_bricks")
  site.fill(4, -1, -m, 4, -1, -2, "polished_andesite")
  site.fill(4, -1, LENGTH + 1, 4, -1, LENGTH - 1 + m, "polished_andesite")
  # Borders leave both entrance paths open.
  for z in (-m, LENGTH - 1 + m):
    site.fill(-m, 0, z, 2, 0, z, "stone_brick_slab[type=bottom]")
    site.fill(6, 0, z, WIDTH - 1 + m, 0, z, "stone_brick_slab[type=bottom]")
  for x in (-m, WIDTH - 1 + m):
    site.fill(x, 0, -m + 1, x, 0, LENGTH - 2 + m, "stone_brick_slab[type=bottom]")


def build_hedges(site):
  m = site.margin
  leaves = "azalea_leaves[persistent=true]"
  for x in (-m + 1, WIDTH - 2 + m):
    site.fill(x, 0, -m + 1, x, 0, LENGTH - 2 + m, leaves)
  for z in (-m + 1, LENGTH - 2 + m):
    site.fill(-m + 2, 0, z, 2, 0, z, leaves)
    site.fill(6, 0, z, WIDTH - 3 + m, 0, z, leaves)
  for x in (-m + 1, WIDTH - 2 + m):
    for z in (-m + 1, LENGTH - 2 + m):
      site.fill(x, 0, z, x, 1, z, "cobblestone_wall")
      site.block(x, 2, z, "lantern")


def build_flowers(site):
  offset = min(2, site.margin - 2)
  for z in (-offset, LENGTH - 1 + offset):
    for x, flower in ((1, "cornflower"), (2, "oxeye_daisy"), (6, "oxeye_daisy"), (7, "cornflower")):
      site.block(x, 0, z, flower)
  for x in (-offset, WIDTH - 1 + offset):
    for z, flower in ((2, "allium"), (4, "oxeye_daisy"), (6, "allium"), (8, "oxeye_daisy")):
      site.block(x, 0, z, flower)
