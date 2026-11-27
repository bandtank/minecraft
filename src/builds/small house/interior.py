"""A furnished cottage with a bed, dining nook, storage, and warm lighting."""


def furnish(site):
  site.fill(3, 1, 2, 5, 1, 6, "moss_carpet")
  site.block(2, 1, 7, "white_bed[facing=north,part=foot]")
  site.block(2, 1, 6, "white_bed[facing=north,part=head]")
  site.block(1, 1, 6, "barrel[facing=up]")
  site.block(1, 2, 6, "lantern")
  site.block(2, 1, 3, "dark_oak_fence")
  site.block(2, 2, 3, "dark_oak_pressure_plate")
  site.block(1, 1, 3, "spruce_stairs[facing=west]")
  site.block(2, 1, 2, "spruce_stairs[facing=north]")
  site.block(7, 1, 2, "crafting_table")
  site.block(6, 1, 2, "barrel[facing=up]")
  site.block(6, 2, 2, "potted_fern")
  site.block(7, 1, 3, "chest[facing=west]")
  site.block(1, 1, 8, "bookshelf")
  site.block(1, 2, 8, "potted_azalea_bush")
  # Place supports before the hanging lights.
  site.fill(1, 4, 1, 7, 4, 1, "dark_oak_log[axis=x]")
  site.fill(1, 4, 9, 7, 4, 9, "dark_oak_log[axis=x]")
  site.block(7, 3, 1, "lantern[hanging=true]")
  site.block(1, 3, 9, "lantern[hanging=true]")
