import importlib.util
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = os.path.join(ROOT, "custom_components", "home_activity")
# The pure parts are tested without Home Assistant, so __init__.py is not run
pkg = types.ModuleType("activity")
pkg.__path__ = [FOLDER]
sys.modules["activity"] = pkg
for name in ("rules", "session", "crypto", "store", "ledger", "index", "cloud", "pieces", "report"):
    spec = importlib.util.spec_from_file_location(f"activity.{name}", os.path.join(FOLDER, f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"activity.{name}"] = module
    spec.loader.exec_module(module)
