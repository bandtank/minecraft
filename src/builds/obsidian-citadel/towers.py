from __future__ import annotations

import math
from .geometry import CastleGeometry
from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from tools.rcon_helper import MinecraftBuilder


class CornerTowers:

  def __init__(self, mc: MinecraftBuilder, geo: CastleGeometry):
    self.mc = mc
    self.geo = geo

  def _get_circle_offsets(self, radius: float):
    """Returns (dx, dz, dist_sq) for a filled disk of given radius."""
    r_ceil = math.ceil(radius)
    r_sq = radius * radius
    cells = []
    for dx in range(-r_ceil, r_ceil + 1):
      for dz in range(-r_ceil, r_ceil + 1):
        d2 = dx * dx + dz * dz
        if d2 <= r_sq:
          cells.append((dx, dz, d2))
    return cells

  def _build_spiral_ring(self):
    """Generates an ordered 24-step circular spiral staircase path at radius ~3.2."""
    steps = 24
    ring = []
    for i in range(steps):
      angle = (2 * math.pi * i) / steps
      sx = round(3.2 * math.cos(angle))
      sz = round(3.2 * math.sin(angle))
      # Tangent vector (-sin, cos) determines stair facing direction
      tx_dir = -math.sin(angle)
      tz_dir = math.cos(angle)
      if abs(tx_dir) >= abs(tz_dir):
        facing = "east" if tx_dir > 0 else "west"
      else:
        facing = "south" if tz_dir > 0 else "north"
      if not ring or (ring[-1][0] != sx or ring[-1][1] != sz):
        ring.append((sx, sz, facing))
    return ring

  def build(self):
    print("3/7 Raising cylindrical corner towers with circular spiral staircases...")
    g = self.geo
    corners = [
        (g.x1 + 3, g.z1 + 3, 1, 1),
        (g.x1 + 3, g.z2 - 3, 1, -1),
        (g.x2 - 3, g.z1 + 3, -1, 1),
        (g.x2 - 3, g.z2 - 3, -1, -1),
    ]
    top_y = g.y + g.tower_height - 1

    # Cylindrical geometry: Outer R=5.5 (11-block diameter), Inner R=4.2, Core R=1.5
    shaft_cells = self._get_circle_offsets(5.5)
    crown_cells = self._get_circle_offsets(6.5)
    spiral_ring = self._build_spiral_ring()

    # Build horizontal column slices so vertical fills are super fast!
    outer_cols = [(dx, dz) for dx, dz, d2 in shaft_cells if d2 > 4.2 * 4.2]
    air_cols = [(dx, dz) for dx, dz, d2 in shaft_cells if 1.5 * 1.5 < d2 <= 4.2 * 4.2]
    core_cols = [(dx, dz) for dx, dz, d2 in shaft_cells if d2 <= 1.5 * 1.5]

    for tx, tz, in_x, in_z in corners:
      # Vertical cylinder shaft
      for dx, dz in outer_cols:
        self.mc.safe_fill(tx + dx, g.y, tz + dz, tx + dx, top_y, tz + dz, "reinforced_deepslate")
      for dx, dz in air_cols:
        self.mc.safe_fill(tx + dx, g.y, tz + dz, tx + dx, top_y, tz + dz, "air")
      for dx, dz in core_cols:
        self.mc.safe_fill(tx + dx, g.y, tz + dz, tx + dx, top_y, tz + dz, "obsidian")

      # Circular spiral staircase climbing all 80 blocks
      for step in range(g.tower_height):
        sx, sz, facing = spiral_ring[step % len(spiral_ring)]
        self.mc.setblock(tx + sx, g.y + step, tz + sz, f"deepslate_brick_stairs[facing={facing}]")
        if step % 12 == 6:
          self.mc.setblock(tx + in_x, g.y + step, tz + in_z, "shroomlight")

      # Ground entrance doorway facing courtyard
      self.mc.safe_fill(tx + (in_x * 4), g.y, tz - 1, tx + (in_x * 6), g.y + 3, tz + 1, "air")
      # Rampart walkway doorway
      rampart_y = g.y + g.wall_height + 1
      self.mc.safe_fill(tx - 1, rampart_y, tz + (in_z * 4), tx + 1, rampart_y + 3, tz + (in_z * 6), "air")

      # Flared circular Netherite observation deck & battlements
      crown_y = g.y + g.tower_height
      for dx, dz, d2 in crown_cells:
        if d2 > 4.2 * 4.2:
          self.mc.setblock(tx + dx, crown_y, tz + dz, "netherite_block")
          if d2 > 5.5 * 5.5 and (dx + dz) % 2 == 0:
            self.mc.setblock(tx + dx, crown_y + 1, tz + dz, "crying_obsidian")
            if (dx * dz) % 6 == 0:
              self.mc.setblock(tx + dx, crown_y + 2, tz + dz, "soul_lantern")
        else:
          self.mc.setblock(tx + dx, crown_y, tz + dz, "air")
