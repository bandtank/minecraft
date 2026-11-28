"""A rectangular road with a configurable surface and clear walking space."""

SETTINGS = {
  "width": ("Width (blocks along X)", 5),
  "length": ("Length (blocks along Z)", 20),
  "material": ("Road surface material", "black_concrete"),
}


def values(profile):
  return {key: profile.settings.get(key, default) for key, (_, default) in SETTINGS.items()}


def validate(profile):
  unknown = set(profile.settings) - SETTINGS.keys()
  if unknown:
    raise ValueError(f"Unknown road settings: {', '.join(sorted(unknown))}")
  settings = values(profile)
  if any(type(settings[key]) is not int or settings[key] < 1 for key in ("width", "length")):
    raise ValueError("Road width and length must be positive whole numbers.")
  if not isinstance(settings["material"], str) or not settings["material"].strip():
    raise ValueError("Road material must be a nonempty block name.")


def bounds(profile):
  o, settings = profile.origin, values(profile)
  return ((o.x, o.y - 1, o.z),
          (o.x + settings["width"] - 1, o.y + 1, o.z + settings["length"] - 1))


def build(mc, profile):
  low, high = bounds(profile)
  x1, surface_y, z1 = low
  x2, top_y, z2 = high
  try:
    mc.forceload(x1, z1, x2, z2, enable=True)
    mc.safe_fill(x1, surface_y + 1, z1, x2, top_y, z2, "air")
    mc.safe_fill(x1, surface_y, z1, x2, surface_y, z2, values(profile)["material"].strip())
    print("Road build complete!")
  finally:
    mc.forceload(x1, z1, x2, z2, enable=False)
