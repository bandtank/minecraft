from __future__ import annotations

from .geometry import CastleGeometry, fill_ring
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

    # Carve only the moat ring; the interior keeps its existing foundation.
    fill_ring(
      self.mc, g.x1 - moat_outer, g.y - 1, g.z1 - moat_outer,
      g.x2 + moat_outer, g.y - 1, g.z2 + moat_outer,
      moat_outer - moat_inner, "air",
    )
    fill_ring(
      self.mc, g.x1 - moat_outer, g.y - 5, g.z1 - moat_outer,
      g.x2 + moat_outer, g.y - 2, g.z2 + moat_outer,
      moat_outer - moat_inner, "lava",
    )
    fill_ring(
      self.mc, g.x1 - moat_outer - 1, g.y - 1, g.z1 - moat_outer - 1,
      g.x2 + moat_outer + 1, g.y - 1, g.z2 + moat_outer + 1,
      1, "magma_block",
    )
