from __future__ import annotations

from .geometry import CastleGeometry
from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from tools.rcon_helper import MinecraftBuilder


class CentralKeep:

  def __init__(self, mc: MinecraftBuilder, geo: CastleGeometry):
    self.mc = mc
    self.geo = geo

  def build(self):
    print("5/7 Building & furnishing 4-story central citadel keep...")
    g = self.geo
    kx1, kz1 = g.cx - 14, g.cz - 14
    kx2, kz2 = g.cx + 14, g.cz + 14
    kh = 36

    # Shell & floors
    self.mc.safe_fill(kx1, g.y, kz1, kx2, g.y + kh, kz2, "obsidian")
    self.mc.safe_fill(kx1 + 1, g.y, kz1 + 1, kx2 - 1, g.y + kh, kz2 - 1, "air")
    for fy in [g.y + 9, g.y + 18, g.y + 27]:
      self.mc.safe_fill(kx1 + 1, fy, kz1 + 1, kx2 - 1, fy, kz2 - 1, "deepslate_tiles")

    # Roof deck & battlements
    roof_y = g.y + kh + 1
    self.mc.safe_fill(kx1 - 1, roof_y, kz1 - 1, kx2 + 1, roof_y, kz2 + 1, "reinforced_deepslate")
    for i in range(kx1 - 1, kx2 + 2, 2):
      self.mc.setblock(i, roof_y + 1, kz1 - 1, "netherite_block")
      self.mc.setblock(i, roof_y + 1, kz2 + 1, "netherite_block")
    for j in range(kz1 - 1, kz2 + 2, 2):
      self.mc.setblock(kx1 - 1, roof_y + 1, j, "netherite_block")
      self.mc.setblock(kx2 + 1, roof_y + 1, j, "netherite_block")

    # Entrance & tinted glass windows
    self.mc.safe_fill(g.cx - 2, g.y, kz2, g.cx + 2, g.y + 4, kz2, "air")
    self.mc.setblock(g.cx - 3, g.y + 3, kz2 + 1, "soul_lantern")
    self.mc.setblock(g.cx + 3, g.y + 3, kz2 + 1, "soul_lantern")

    for wy in [g.y + 11, g.y + 20, g.y + 29]:
      self.mc.safe_fill(g.cx - 5, wy, kz1, g.cx + 5, wy + 4, kz1, "tinted_glass")
      self.mc.safe_fill(kx1, wy, g.cz - 5, kx1, wy + 4, g.cz + 5, "tinted_glass")
      self.mc.safe_fill(kx2, wy, g.cz - 5, kx2, wy + 4, g.cz + 5, "tinted_glass")

    # Interior staircase
    for floor_idx in range(4):
      base_y = g.y + (floor_idx * 9)
      for s in range(9):
        self.mc.setblock(kx1 + 2, base_y + s, kz1 + 3 + s, "deepslate_brick_stairs[facing=south]")
        self.mc.setblock(kx1 + 3, base_y + s, kz1 + 3 + s, "deepslate_brick_stairs[facing=south]")
      cut_y = base_y + 9 if floor_idx < 3 else roof_y
      self.mc.safe_fill(kx1 + 2, cut_y, kz1 + 3, kx1 + 3, cut_y, kz1 + 12, "air")

    self._furnish_floor_1_throne_hall(g, kx1, kz1, kx2, kz2)
    self._furnish_floor_2_armory_and_storage(g, kx1, kz1, kx2, kz2)
    self._furnish_floor_3_enchanting_library(g, kx1, kz1, kx2, kz2)
    self._furnish_floor_4_war_room_and_quarters(g, kx1, kz1, kx2, kz2)
    self._build_roof_beacon(g, roof_y)

  def _furnish_floor_1_throne_hall(self, g, kx1, kz1, kx2, kz2):
    # Red carpet runner from entrance to throne dais
    self.mc.safe_fill(g.cx - 1, g.y, kz1 + 6, g.cx + 1, g.y, kz2 - 1, "red_carpet")
    # Throne dais at North end
    self.mc.safe_fill(g.cx - 3, g.y, kz1 + 2, g.cx + 3, g.y, kz1 + 5, "polished_blackstone_slab")
    self.mc.safe_fill(g.cx - 1, g.y + 1, kz1 + 2, g.cx + 1, g.y + 1, kz1 + 3, "netherite_block")
    self.mc.setblock(g.cx, g.y + 2, kz1 + 2, "quartz_stairs[facing=south]")
    self.mc.setblock(g.cx - 1, g.y + 2, kz1 + 2, "gold_block")
    self.mc.setblock(g.cx + 1, g.y + 2, kz1 + 2, "gold_block")
    # Banquet tables along East & West walls
    for z in range(g.cz - 4, g.cz + 7, 2):
      self.mc.setblock(kx2 - 4, g.y, z, "dark_oak_fence")
      self.mc.setblock(kx2 - 4, g.y + 1, z, "dark_oak_pressure_plate")
      self.mc.setblock(kx2 - 3, g.y, z, "dark_oak_stairs[facing=west]")
      self.mc.setblock(kx2 - 5, g.y, z, "dark_oak_stairs[facing=east]")
    # Hanging chandeliers
    for cz_off in [-6, 6]:
      self.mc.safe_fill(g.cx, g.y + 6, g.cz + cz_off, g.cx, g.y + 8, g.cz + cz_off, "chain")
      self.mc.setblock(g.cx, g.y + 5, g.cz + cz_off, "shroomlight")

  def _furnish_floor_2_armory_and_storage(self, g, kx1, kz1, kx2, kz2):
    fy = g.y + 10
    # Smelting & Forging Station (East wall)
    for z in range(g.cz - 6, g.cz + 7):
      self.mc.setblock(kx2 - 1, fy, z, "blast_furnace[facing=west]")
      self.mc.setblock(kx2 - 1, fy + 1, z, "smoker[facing=west]")
    self.mc.setblock(kx2 - 3, fy, g.cz - 2, "anvil[facing=north]")
    self.mc.setblock(kx2 - 3, fy, g.cz, "grindstone[face=floor,facing=west]")
    self.mc.setblock(kx2 - 3, fy, g.cz + 2, "smithing_table")
    # Double Chest Vault Rows (Center & South)
    for x in [g.cx - 3, g.cx + 2]:
      for z in range(g.cz - 4, g.cz + 9, 2):
        self.mc.setblock(x, fy, z, "chest[facing=east,type=left]")
        self.mc.setblock(x + 1, fy, z, "chest[facing=east,type=right]")
        self.mc.setblock(x, fy + 1, z, "barrel[facing=up]")
        self.mc.setblock(x + 1, fy + 1, z, "barrel[facing=up]")

  def _furnish_floor_3_enchanting_library(self, g, kx1, kz1, kx2, kz2):
    fy = g.y + 19
    # Full Level-30 Enchanting Setup in center
    self.mc.setblock(g.cx, fy, g.cz, "enchanting_table")
    for dx in range(-2, 3):
      for dz in range(-2, 3):
        if abs(dx) == 2 or abs(dz) == 2:
          if not (dx == 0 and dz == 2):
            self.mc.setblock(g.cx + dx, fy, g.cz + dz, "bookshelf")
            self.mc.setblock(g.cx + dx, fy + 1, g.cz + dz, "bookshelf")
    # Brewing & Alchemy corner (Southeast)
    for x in range(g.cx + 5, kx2 - 1):
      self.mc.setblock(x, fy, kz2 - 1, "brewing_stand")
      self.mc.setblock(x, fy, kz2 - 3, "cauldron")
    self.mc.setblock(g.cx + 4, fy, g.cz, "ender_chest[facing=west]")
    self.mc.setblock(g.cx + 4, fy + 1, g.cz, "soul_lantern")

  def _furnish_floor_4_war_room_and_quarters(self, g, kx1, kz1, kx2, kz2):
    fy = g.y + 28
    # Central War Strategy Table
    self.mc.safe_fill(g.cx - 3, fy, g.cz - 2, g.cx + 3, fy, g.cz + 2, "cartography_table")
    for x in range(g.cx - 3, g.cx + 4):
      self.mc.setblock(x, fy, g.cz - 3, "dark_oak_stairs[facing=south]")
      self.mc.setblock(x, fy, g.cz + 3, "dark_oak_stairs[facing=north]")
    # Royal Sleeping Quarters (Southeast)
    self.mc.setblock(kx2 - 2, fy, kz2 - 2, "red_bed[facing=east,part=head]")
    self.mc.setblock(kx2 - 3, fy, kz2 - 2, "red_bed[facing=east,part=foot]")
    self.mc.setblock(kx2 - 2, fy, kz2 - 3, "red_bed[facing=east,part=head]")
    self.mc.setblock(kx2 - 3, fy, kz2 - 3, "red_bed[facing=east,part=foot]")
    self.mc.setblock(kx2 - 2, fy, kz2 - 5, "jukebox")
    self.mc.setblock(kx2 - 2, fy + 1, kz2 - 5, "soul_lantern")

  def _build_roof_beacon(self, g, roof_y):
    # Full 9x9 Netherite Beacon Pyramid on Keep Roof
    self.mc.safe_fill(g.cx - 4, roof_y + 1, g.cz - 4, g.cx + 4, roof_y + 1, g.cz + 4, "netherite_block")
    self.mc.safe_fill(g.cx - 3, roof_y + 2, g.cz - 3, g.cx + 3, roof_y + 2, g.cz + 3, "netherite_block")
    self.mc.safe_fill(g.cx - 2, roof_y + 3, g.cz - 2, g.cx + 2, roof_y + 3, g.cz + 2, "netherite_block")
    self.mc.safe_fill(g.cx - 1, roof_y + 4, g.cz - 1, g.cx + 1, roof_y + 4, g.cz + 1, "netherite_block")
    self.mc.setblock(g.cx, roof_y + 5, g.cz, "beacon")
    self.mc.setblock(g.cx, roof_y + 6, g.cz, "purple_stained_glass")
