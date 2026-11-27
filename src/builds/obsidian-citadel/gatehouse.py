from __future__ import annotations

from .geometry import CastleGeometry
from typing import TYPE_CHECKING

if TYPE_CHECKING:
  from tools.rcon_helper import MinecraftBuilder


class GatehouseAndBridge:

  def __init__(self, mc: MinecraftBuilder, geo: CastleGeometry):
    self.mc = mc
    self.geo = geo

  def build(self):
    print("4/7 Building South gatehouse, retractable bridge & working portcullis...")
    g = self.geo

    # Obsidian bridge across lava moat
    self.mc.safe_fill(
        g.cx - 3, g.y - 1, g.z2 + 1, g.cx + 3, g.y - 1, g.z2 + 12, "obsidian"
    )
    self.mc.safe_fill(
        g.cx - 4, g.y, g.z2 + 1, g.cx - 4, g.y, g.z2 + 12, "crying_obsidian"
    )
    self.mc.safe_fill(
        g.cx + 4, g.y, g.z2 + 1, g.cx + 4, g.y, g.z2 + 12, "crying_obsidian"
    )
    for bz in range(g.z2 + 2, g.z2 + 12, 3):
      self.mc.setblock(g.cx - 4, g.y + 1, bz, "soul_lantern")
      self.mc.setblock(g.cx + 4, g.y + 1, bz, "soul_lantern")

    # Netherite Gatehouse pillars & murder-hole ceiling
    arch_top = g.y + g.wall_height + 6
    self.mc.safe_fill(
        g.cx - 6, g.y, g.z2 - 2, g.cx - 4, arch_top, g.z2 + 3, "netherite_block"
    )
    self.mc.safe_fill(
        g.cx + 4, g.y, g.z2 - 2, g.cx + 6, arch_top, g.z2 + 3, "netherite_block"
    )
    self.mc.safe_fill(
        g.cx - 6,
        g.y + 8,
        g.z2 - 2,
        g.cx + 6,
        arch_top,
        g.z2 + 3,
        "netherite_block",
    )

    # Tunnel & iron bars portcullis
    self.mc.safe_fill(
        g.cx - 3, g.y, g.z2 - 2, g.cx + 3, g.y + 6, g.z2 + 3, "air"
    )
    self.mc.safe_fill(
        g.cx - 3, g.y, g.z2 + 1, g.cx + 3, g.y + 6, g.z2 + 1, "iron_bars"
    )

    # Murder holes in gatehouse roof with downward arrow dispensers
    arrow_nbt = '{Items:[{Slot:0b,id:"minecraft:tipped_arrow",count:64,components:{"minecraft:potion_contents":{potion:"minecraft:harming"}}}]}'
    for mx in [g.cx - 2, g.cx, g.cx + 2]:
      self.mc.setblock(mx, g.y + 7, g.z2, "iron_bars")
      self.mc.setblock(mx, g.y + 8, g.z2, f"dispenser[facing=down]{arrow_nbt}")
      self.mc.setblock(mx, g.y + 9, g.z2, "redstone_wire")
    self.mc.setblock(g.cx - 3, g.y + 9, g.z2, "lever[face=floor,facing=east]")

    # Working Gate Command Blocks
    open_cmd = (
        f"fill {g.cx - 3} {g.y} {g.z2 + 1} {g.cx + 3} {g.y + 5} {g.z2 + 1} air"
    )
    close_cmd = (
        f"fill {g.cx - 3} {g.y} {g.z2 + 1} {g.cx + 3} {g.y + 6} {g.z2 + 1}"
        " iron_bars"
    )

    # Lockdown Command Block (drops portcullis AND retracts middle of lava bridge!)
    lockdown_cmd = (
        f"fill {g.cx - 3} {g.y - 1} {g.z2 + 4} {g.cx + 3} {g.y - 1} {g.z2 + 9} air"
    )
    restore_bridge_cmd = (
        f"fill {g.cx - 3} {g.y - 1} {g.z2 + 4} {g.cx + 3} {g.y - 1} {g.z2 + 9} obsidian"
    )

    controls = [
        (g.cx - 4, g.z2 - 2, g.z2 - 3, "north", open_cmd),
        (g.cx + 4, g.z2 - 2, g.z2 - 3, "north", close_cmd),
        (g.cx - 4, g.z2 + 3, g.z2 + 4, "south", open_cmd),
        (g.cx + 4, g.z2 + 3, g.z2 + 4, "south", close_cmd),
        # Bridge Trap / Restore buttons on inner gatehouse walls
        (g.cx - 5, g.z2 - 2, g.z2 - 3, "north", restore_bridge_cmd),
        (g.cx + 5, g.z2 - 2, g.z2 - 3, "north", lockdown_cmd),
    ]
    for bx, cmd_z, btn_z, facing, command_str in controls:
      self.mc.setblock(
          bx, g.y + 1, cmd_z, f'command_block{{Command:"{command_str}"}}'
      )
      self.mc.setblock(bx, g.y + 2, btn_z, f"stone_button[facing={facing}]")
