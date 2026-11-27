from __future__ import annotations

from .geometry import CastleGeometry
from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from tools.rcon_helper import MinecraftBuilder


class CurtainWalls:

  def __init__(self, mc: MinecraftBuilder, geo: CastleGeometry):
    self.mc = mc
    self.geo = geo

  def build(self):
    print("2/7 Building solid blast-proof walls & automated wall defenses...")
    g = self.geo
    wh = g.wall_height - 1

    # Solid 3-thick blast-proof wall (outer obsidian, inner 2 layers reinforced deepslate, no water)
    self.mc.safe_fill(g.x1, g.y, g.z1, g.x2, g.y + wh, g.z2, "obsidian")
    self.mc.safe_fill(
        g.x1 + 1,
        g.y,
        g.z1 + 1,
        g.x2 - 1,
        g.y + wh,
        g.z2 - 1,
        "reinforced_deepslate",
    )
    self.mc.safe_fill(
        g.x1 + 3, g.y, g.z1 + 3, g.x2 - 3, g.y + wh, g.z2 - 3, "air"
    )

    top = g.y + g.wall_height
    self.mc.safe_fill(
        g.x1 - 1,
        top,
        g.z1 - 1,
        g.x2 + 1,
        top,
        g.z2 + 1,
        "reinforced_deepslate",
    )
    self.mc.safe_fill(g.x1 + 4, top, g.z1 + 4, g.x2 - 4, top, g.z2 - 4, "air")

    # Battlements & Soul Lanterns
    for wx in range(g.x1 - 1, g.x2 + 2, 2):
      self.mc.setblock(wx, top + 1, g.z1 - 1, "crying_obsidian")
      self.mc.setblock(wx, top + 1, g.z2 + 1, "crying_obsidian")
      if (wx - g.x1) % 8 == 0:
        self.mc.setblock(wx, top + 2, g.z1 - 1, "soul_lantern")
        self.mc.setblock(wx, top + 2, g.z2 + 1, "soul_lantern")

    for wz in range(g.z1 - 1, g.z2 + 2, 2):
      self.mc.setblock(g.x1 - 1, top + 1, wz, "crying_obsidian")
      self.mc.setblock(g.x2 + 1, top + 1, wz, "crying_obsidian")
      if (wz - g.z1) % 8 == 0:
        self.mc.setblock(g.x1 - 1, top + 2, wz, "soul_lantern")
        self.mc.setblock(g.x2 + 1, top + 2, wz, "soul_lantern")

    # Automated Fire-Charge Dispenser Turrets along South (+Z) & North (-Z) walls
    fire_nbt = '{Items:[{Slot:0b,id:"minecraft:fire_charge",count:64},{Slot:1b,id:"minecraft:fire_charge",count:64}]}'
    for offset in [-22, -12, 12, 22]:
      tx = g.cx + offset
      # South wall turret
      self.mc.setblock(tx, top + 1, g.z2 + 1, f"dispenser[facing=south]{fire_nbt}")
      self.mc.setblock(tx, top + 1, g.z2, "observer[facing=south]")
      self.mc.setblock(tx, top + 1, g.z2 - 1, "lever[face=floor,facing=north]")
      # North wall turret
      self.mc.setblock(tx, top + 1, g.z1 - 1, f"dispenser[facing=north]{fire_nbt}")
      self.mc.setblock(tx, top + 1, g.z1, "observer[facing=north]")
      self.mc.setblock(tx, top + 1, g.z1 + 1, "lever[face=floor,facing=south]")
