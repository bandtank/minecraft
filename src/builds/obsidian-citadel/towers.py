from __future__ import annotations

import math
from .geometry import CastleGeometry, fill_columns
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

  def _build_shaft(self, tx, tz):
    g = self.geo
    cells = self._get_circle_offsets(5.5)
    materials = {
      "reinforced_deepslate": [(tx + dx, tz + dz) for dx, dz, d2 in cells if d2 > 4.2 ** 2],
      "air": [(tx + dx, tz + dz) for dx, dz, d2 in cells if 1.5 ** 2 < d2 <= 4.2 ** 2],
      "obsidian": [(tx + dx, tz + dz) for dx, dz, d2 in cells if d2 <= 1.5 ** 2],
    }
    for block, footprint in materials.items():
      fill_columns(self.mc, footprint, g.y, g.y + g.tower_height - 1, block)

  def _build_stairs(self, tx, tz, in_x, in_z):
    g = self.geo
    ring = self._build_spiral_ring()
    period = min(g.tower_height, math.lcm(len(ring), 12))
    # Stairs and lighting repeat together. Build one period, then copy it upward.
    for step in range(period):
      sx, sz, facing = ring[step % len(ring)]
      self.mc.setblock(tx + sx, g.y + step, tz + sz, f"deepslate_brick_stairs[facing={facing}]")
      if step % 12 == 6:
        self.mc.setblock(tx + in_x, g.y + step, tz + in_z, "shroomlight")
    for start in range(period, g.tower_height, period):
      height = min(period, g.tower_height - start)
      self.mc.clone(
        tx - 3, g.y, tz - 3, tx + 3, g.y + height - 1, tz + 3,
        tx - 3, g.y + start, tz - 3,
      )

  def _cut_doorways(self, tx, tz, in_x, in_z):
    g = self.geo
    self.mc.safe_fill(tx + in_x * 4, g.y, tz - 1, tx + in_x * 6, g.y + 3, tz + 1, "air")
    rampart_y = g.y + g.wall_height + 1
    self.mc.safe_fill(
      tx - 1, rampart_y, tz + in_z * 4,
      tx + 1, rampart_y + 3, tz + in_z * 6, "air",
    )

  def _build_crown(self, tx, tz):
    g = self.geo
    y = g.y + g.tower_height
    cells = self._get_circle_offsets(6.5)
    deck = [(tx + dx, tz + dz) for dx, dz, d2 in cells if d2 > 4.2 ** 2]
    opening = [(tx + dx, tz + dz) for dx, dz, d2 in cells if d2 <= 4.2 ** 2]
    battlements = [(tx + dx, tz + dz) for dx, dz, d2 in cells
                   if d2 > 5.5 ** 2 and (dx + dz) % 2 == 0]
    lanterns = [(tx + dx, tz + dz) for dx, dz, d2 in cells
                if d2 > 5.5 ** 2 and (dx + dz) % 2 == 0 and dx * dz % 6 == 0]
    fill_columns(self.mc, deck, y, y, "netherite_block")
    fill_columns(self.mc, opening, y, y, "air")
    fill_columns(self.mc, battlements, y + 1, y + 1, "crying_obsidian")
    fill_columns(self.mc, lanterns, y + 2, y + 2, "soul_lantern")

  def build(self):
    print("3/7 Raising cylindrical corner towers with circular spiral staircases...")
    g = self.geo
    corners = [
      (g.x1 + 3, g.z1 + 3, 1, 1),
      (g.x1 + 3, g.z2 - 3, 1, -1),
      (g.x2 - 3, g.z1 + 3, -1, 1),
      (g.x2 - 3, g.z2 - 3, -1, -1),
    ]
    for tx, tz, in_x, in_z in corners:
      self._build_shaft(tx, tz)
      self._build_stairs(tx, tz, in_x, in_z)
      self._cut_doorways(tx, tz, in_x, in_z)
      self._build_crown(tx, tz)
