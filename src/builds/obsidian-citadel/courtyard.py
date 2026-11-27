from __future__ import annotations

from .geometry import CastleGeometry
from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from tools.rcon_helper import MinecraftBuilder


class Courtyard:

  def __init__(self, mc: MinecraftBuilder, geo: CastleGeometry):
    self.mc = mc
    self.geo = geo

  def build(self):
    print("6/7 Building courtyard structures (Barracks, Stables, Forge, Well & Golems)...")
    g = self.geo

    # 1. Main Grand Avenue & Cross-Paths
    self.mc.safe_fill(g.cx - 3, g.y - 1, g.cz + 15, g.cx + 3, g.y - 1, g.z2 - 3, "polished_blackstone")
    self.mc.safe_fill(g.x1 + 10, g.y - 1, g.cz - 2, g.x2 - 10, g.y - 1, g.cz + 2, "polished_blackstone")
    for offset in [-4, 4]:
      self.mc.safe_fill(g.cx + offset, g.y - 2, g.cz + 15, g.cx + offset, g.y - 2, g.z2 - 3, "shroomlight")
      self.mc.safe_fill(g.cx + offset, g.y - 1, g.cz + 15, g.cx + offset, g.y - 1, g.z2 - 3, "tinted_glass")

    # 2. West Courtyard: Garrison Barracks (x1+8..x1+20, cz+6..cz+24)
    bx1, bz1, bx2, bz2 = g.x1 + 8, g.cz + 6, g.x1 + 20, g.cz + 24
    self.mc.safe_fill(bx1, g.y, bz1, bx2, g.y + 5, bz2, "deepslate_bricks")
    self.mc.safe_fill(bx1 + 1, g.y, bz1 + 1, bx2 - 1, g.y + 4, bz2 - 1, "air")
    self.mc.safe_fill(bx1 - 1, g.y + 5, bz1 - 1, bx2 + 1, g.y + 5, bz2 + 1, "dark_oak_planks")
    # Doorway facing avenue
    self.mc.safe_fill(bx2, g.y, bz1 + 8, bx2, g.y + 2, bz1 + 10, "air")
    self.mc.setblock(bx2 + 1, g.y + 2, bz1 + 7, "soul_lantern")
    self.mc.setblock(bx2 + 1, g.y + 2, bz1 + 11, "soul_lantern")
    # Bunk beds & chests inside barracks
    for z in range(bz1 + 2, bz2 - 1, 3):
      self.mc.setblock(bx1 + 1, g.y, z, "blue_bed[facing=west,part=head]")
      self.mc.setblock(bx1 + 2, g.y, z, "blue_bed[facing=west,part=foot]")
      self.mc.setblock(bx1 + 1, g.y, z + 1, "chest[facing=east]")

    # 3. East Courtyard: Royal Stables & Training Yard (x2-20..x2-8, cz+6..cz+24)
    sx1, sz1, sx2, sz2 = g.x2 - 20, g.cz + 6, g.x2 - 8, g.cz + 24
    self.mc.safe_fill(sx1, g.y + 4, sz1, sx2, g.y + 4, sz2, "spruce_planks")
    for z in range(sz1, sz2 + 1, 6):
      self.mc.safe_fill(sx1, g.y, z, sx2, g.y + 3, z, "dark_oak_fence")
      self.mc.safe_fill(sx1, g.y, z, sx1, g.y + 3, z, "dark_oak_log")
      self.mc.safe_fill(sx2, g.y, z, sx2, g.y + 3, z, "dark_oak_log")
      if z < sz2:
        self.mc.setblock(sx1, g.y, z + 3, "dark_oak_fence_gate[facing=west]")
        self.mc.setblock(sx2 - 1, g.y, z + 2, "hay_block")
        self.mc.setblock(sx2 - 1, g.y, z + 4, "cauldron[level=3]")
        self.mc.cmd(f"summon minecraft:horse {sx1 + 5} {g.y} {z + 3}")

    # 4. Northwest Courtyard: Blacksmith Foundry & Wishing Well
    fx1, fz1, fx2, fz2 = g.x1 + 8, g.z1 + 8, g.x1 + 20, g.z1 + 20
    self.mc.safe_fill(fx1, g.y, fz1, fx2, g.y + 5, fz2, "blackstone")
    self.mc.safe_fill(fx1 + 1, g.y, fz1 + 1, fx2 - 1, g.y + 4, fz2 - 1, "air")
    self.mc.safe_fill(fx2, g.y, fz1 + 4, fx2, g.y + 2, fz1 + 7, "air")
    # Lava forge pit inside blacksmith
    self.mc.safe_fill(fx1 + 2, g.y, fz1 + 2, fx1 + 4, g.y, fz1 + 4, "obsidian")
    self.mc.setblock(fx1 + 3, g.y, fz1 + 3, "lava")
    self.mc.setblock(fx1 + 5, g.y, fz1 + 3, "anvil[facing=south]")

    # 5. Northeast Courtyard: Nether Portal Shrine
    px, pz = g.x2 - 14, g.z1 + 14
    self.mc.safe_fill(px - 2, g.y, pz, px + 2, g.y + 5, pz, "obsidian")
    self.mc.safe_fill(px - 1, g.y + 1, pz, px + 1, g.y + 4, pz, "nether_portal")

    # 6. Spawn Iron Golem Defenders in Courtyard
    for gx, gz in [(g.cx - 8, g.z2 - 8), (g.cx + 8, g.z2 - 8), (g.cx - 18, g.cz), (g.cx + 18, g.cz)]:
      self.mc.cmd(f"summon minecraft:iron_golem {gx} {g.y} {gz}")
