"""A rectangular polished-andesite road with clear walking space."""

SETTINGS = {
  "width": ("Width (blocks along X)", 5),
  "length": ("Length (blocks along Z)", 20),
}


def values(profile):
  return {key: profile.settings.get(key, default) for key, (_, default) in SETTINGS.items()}


def validate(profile):
  unknown = set(profile.settings) - SETTINGS.keys()
  if unknown:
    raise ValueError(f"Unknown road settings: {', '.join(sorted(unknown))}")
  if any(type(value) is not int or value < 1 for value in values(profile).values()):
    raise ValueError("Road width and length must be positive whole numbers.")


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
    mc.safe_fill(x1, surface_y, z1, x2, surface_y, z2, "polished_andesite")
    print("Road build complete!")
  finally:
    mc.forceload(x1, z1, x2, z2, enable=False)
