"""Local coordinates for a nine-by-eleven cottage and its garden."""
from dataclasses import dataclass

WIDTH = 9
LENGTH = 11
WALL_TOP = 4
ROOF_BASE = 5
ROOF_TOP = 10
CHIMNEY_TOP = 12


@dataclass
class Site:
  mc: object
  origin: object
  margin: int

  def fill(self, x1, y1, z1, x2, y2, z2, block):
    o = self.origin
    self.mc.safe_fill(o.x + x1, o.y + y1, o.z + z1,
                      o.x + x2, o.y + y2, o.z + z2, block)

  def block(self, x, y, z, block):
    o = self.origin
    self.mc.setblock(o.x + x, o.y + y, o.z + z, block)
