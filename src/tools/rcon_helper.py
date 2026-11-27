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
    tag = getattr(self, "entity_tag", None)
    if tag and command.startswith("summon "):
      from .plot_snapshot import tag_summon
      command = tag_summon(command, tag)
    try:
      response = self.client.run(command)
    except OSError:
      self.close()
      time.sleep(0.2)
      self.client = self._connect()
      response = self.client.run(command)
    time.sleep(self.delay)
    return response

  def setblock(self, x: int, y: int, z: int, block: str):
    self.cmd(f"setblock {x} {y} {z} {block}")

  def safe_fill(
      self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int, block: str
  ):
    """Split oversized volumes along their longest axis; keep small fills intact."""
    lower = [min(x1, x2), min(y1, y2), min(z1, z2)]
    upper = [max(x1, x2), max(y1, y2), max(z1, z2)]
    pending = [(lower, upper)]
    while pending:
      lower, upper = pending.pop()
      sizes = [high - low + 1 for low, high in zip(lower, upper)]
      volume = sizes[0] * sizes[1] * sizes[2]
      if volume <= 32768:
        self.cmd(f"fill {' '.join(map(str, lower))} {' '.join(map(str, upper))} {block}")
        continue
      axis = max(range(3), key=sizes.__getitem__)
      middle = (lower[axis] + upper[axis]) // 2
      first_upper = upper.copy()
      first_upper[axis] = middle
      second_lower = lower.copy()
      second_lower[axis] = middle + 1
      pending.append((second_lower, upper))
      pending.append((lower, first_upper))

  def clone(self, x1, y1, z1, x2, y2, z2, target_x, target_y, target_z):
    """Copy a small, nonoverlapping region, including its air blocks."""
    self.cmd(
      f"clone {x1} {y1} {z1} {x2} {y2} {z2} "
      f"{target_x} {target_y} {target_z} replace normal"
    )

  def forceload(self, x1: int, z1: int, x2: int, z2: int, enable: bool = True):
    action = "add" if enable else "remove"
    self.cmd(f"forceload {action} {x1} {z1} {x2} {z2}")
