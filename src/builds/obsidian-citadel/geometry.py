class CastleGeometry:

  def __init__(
      self,
      x: int,
      y: int,
      z: int,
      width: int,
      length: int,
      wall_height: int,
      tower_height: int,
  ):
    self.x1 = x
    self.y = y
    self.z1 = z
    self.width = width
    self.length = length
    self.x2 = x + width
    self.z2 = z + length
    self.cx = x + width // 2
    self.cz = z + length // 2
    self.wall_height = wall_height
    self.tower_height = tower_height


def fill_ring(mc, x1, y1, z1, x2, y2, z2, thickness, block):
  """Fill four nonoverlapping sides of a rectangular ring."""
  mc.safe_fill(x1, y1, z1, x2, y2, z1 + thickness - 1, block)
  mc.safe_fill(x1, y1, z2 - thickness + 1, x2, y2, z2, block)
  mc.safe_fill(x1, y1, z1 + thickness, x1 + thickness - 1, y2, z2 - thickness, block)
  mc.safe_fill(x2 - thickness + 1, y1, z1 + thickness, x2, y2, z2 - thickness, block)


def fill_columns(mc, cells, bottom, top, block):
  """Merge an X/Z footprint into solid rectangular columns."""
  remaining = set(cells)
  while remaining:
    x1, z1 = min(remaining)
    z2 = z1
    while (x1, z2 + 1) in remaining:
      z2 += 1
    x2 = x1
    while all((x2 + 1, z) in remaining for z in range(z1, z2 + 1)):
      x2 += 1
    for x in range(x1, x2 + 1):
      for z in range(z1, z2 + 1):
        remaining.remove((x, z))
    mc.safe_fill(x1, bottom, z1, x2, top, z2, block)
