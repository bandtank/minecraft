from __future__ import annotations

from .geometry import CastleGeometry
from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from tools.rcon_helper import MinecraftBuilder


class FoundationAndMoat:

  def __init__(self, mc: MinecraftBuilder, geo: CastleGeometry):
    self.mc = mc
    self.geo = geo

  def build(self):
    print("1/7 Laying obsidian sub-floor and lava moat...")
    g = self.geo
    moat_outer, moat_inner = 10, 2

    self.mc.safe_fill(
        g.x1 - moat_outer - 2,
        g.y - 7,
        g.z1 - moat_outer - 2,
        g.x2 + moat_outer + 2,
        g.y - 2,
        g.z2 + moat_outer + 2,
        "obsidian",
    )
    self.mc.safe_fill(
        g.x1 - moat_outer - 2,
        g.y - 1,
        g.z1 - moat_outer - 2,
        g.x2 + moat_outer + 2,
        g.y - 1,
        g.z2 + moat_outer + 2,
        "deepslate_tiles",
    )

    self.mc.safe_fill(
        g.x1 - moat_outer,
        g.y - 5,
        g.z1 - moat_outer,
        g.x2 + moat_outer,
        g.y - 1,
        g.z2 + moat_outer,
        "air",
    )
    self.mc.safe_fill(
        g.x1 - moat_outer,
        g.y - 5,
        g.z1 - moat_outer,
        g.x2 + moat_outer,
        g.y - 2,
        g.z2 + moat_outer,
        "lava",
    )

    # Magma block perimeter hazard along outer moat lip
    for x in range(g.x1 - moat_outer - 1, g.x2 + moat_outer + 2):
      self.mc.setblock(x, g.y - 1, g.z1 - moat_outer - 1, "magma_block")
      self.mc.setblock(x, g.y - 1, g.z2 + moat_outer + 1, "magma_block")
    for z in range(g.z1 - moat_outer - 1, g.z2 + moat_outer + 2):
      self.mc.setblock(g.x1 - moat_outer - 1, g.y - 1, z, "magma_block")
      self.mc.setblock(g.x2 + moat_outer + 1, g.y - 1, z, "magma_block")

    self.mc.safe_fill(
        g.x1 - moat_inner,
        g.y - 6,
        g.z1 - moat_inner,
        g.x2 + moat_inner,
        g.y - 2,
        g.z2 + moat_inner,
        "obsidian",
    )
    self.mc.safe_fill(
        g.x1 - moat_inner,
        g.y - 1,
        g.z1 - moat_inner,
        g.x2 + moat_inner,
        g.y - 1,
        g.z2 + moat_inner,
        "deepslate_tiles",
    )
