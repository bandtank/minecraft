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
