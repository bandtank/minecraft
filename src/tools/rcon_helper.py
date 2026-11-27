import shlex
import time
from rcon.source import Client


class MinecraftBuilder:

  def __init__(self, host: str, port: int, password: str, delay: float = 0.025):
    self.host = host
    self.port = port
    self.password = password
    self.delay = delay
    self.client = self._connect()

  def _connect(self) -> Client:
    client = Client(self.host, self.port, passwd=self.password)
    client.connect(login=True)
    return client

  def close(self):
    try:
      self.client.close()
    except Exception:
      pass

  def cmd(self, command: str):
    parts = shlex.split(command)
    try:
      self.client.run(*parts)
    except OSError:
      self.close()
      time.sleep(0.2)
      self.client = self._connect()
      self.client.run(*parts)
    time.sleep(self.delay)

  def setblock(self, x: int, y: int, z: int, block: str):
    self.cmd(f"setblock {x} {y} {z} {block}")

  def safe_fill(
      self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int, block: str
  ):
    """Slices volumes into chunks under Minecraft's 32,768 block /fill limit."""
    min_x, max_x = min(x1, x2), max(x1, x2)
    min_y, max_y = min(y1, y2), max(y1, y2)
    min_z, max_z = min(z1, z2), max(z1, z2)

    for x_start in range(min_x, max_x + 1, 40):
      x_end = min(x_start + 39, max_x)
      sub_area = (x_end - x_start + 1) * (max_z - min_z + 1)
      y_step = max(1, 25000 // max(1, sub_area))

      for y_start in range(min_y, max_y + 1, y_step):
        y_end = min(y_start + y_step - 1, max_y)
        self.cmd(
            f"fill {x_start} {y_start} {min_z} {x_end} {y_end} {max_z} {block}"
        )

  def forceload(self, x1: int, z1: int, x2: int, z2: int, enable: bool = True):
    action = "add" if enable else "remove"
    self.cmd(f"forceload {action} {x1} {z1} {x2} {z2}")
