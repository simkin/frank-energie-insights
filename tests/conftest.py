"""Load the pure modules without importing Home Assistant (the package __init__ needs it)."""

import sys
import types
from pathlib import Path

PKG = "custom_components.frank_energie_insights"
ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "frank_energie_insights"

for name, path in (("custom_components", ROOT.parent), (PKG, ROOT)):
    if name not in sys.modules:
        module = types.ModuleType(name)
        module.__path__ = [str(path)]
        sys.modules[name] = module
