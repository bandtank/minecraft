"""A small, furnished cottage and landscaped demonstration plot."""
from .garden import build_flowers, build_hedges, build_paths, prepare_plot
from .geometry import CHIMNEY_TOP, LENGTH, WIDTH, Site
from .house import build_entrances, build_shell, build_windows
from .interior import furnish
from .roof import build_chimney, build_roof

SETTINGS = {"yard_margin": ("Grass and landscaping margin", 4)}


def yard_margin(profile):
  return profile.settings.get("yard_margin", SETTINGS["yard_margin"][1])


def validate(profile):
  unknown = set(profile.settings) - SETTINGS.keys()
  if unknown:
    raise ValueError(f"Unknown small house settings: {', '.join(sorted(unknown))}")
  margin = yard_margin(profile)
  if type(margin) is not int or margin < 3:
    raise ValueError("The lawn margin must be an integer of at least 3 to fit the landscaping.")


def bounds(profile):
  o = profile.origin
  margin = yard_margin(profile)
  return ((o.x - margin, o.y - 2, o.z - margin),
          (o.x + WIDTH - 1 + margin, o.y + CHIMNEY_TOP, o.z + LENGTH - 1 + margin))


def build(mc, profile):
  site = Site(mc, profile.origin, yard_margin(profile))
  low, high = bounds(profile)
  try:
    mc.forceload(low[0], low[2], high[0], high[2], enable=True)
    print("1/4 Preparing the lawn and cottage shell...")
    prepare_plot(site)
    build_shell(site)
    build_windows(site)
    print("2/4 Building the pitched roof and chimney...")
    build_roof(site)
    build_chimney(site)
    print("3/4 Adding doors, porch, and furnishings...")
    build_entrances(site)
    furnish(site)
    print("4/4 Landscaping the garden...")
    build_paths(site)
    build_hedges(site)
    build_flowers(site)
    print("Small house build complete!")
  finally:
    mc.forceload(low[0], low[2], high[0], high[2], enable=False)
