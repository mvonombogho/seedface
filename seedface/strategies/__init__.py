"""Strategy registry.

Every .py file in this folder (except base.py) that defines a module-level
STRATEGY class is picked up automatically. To make a new strategy, copy one of
the files, rename it, change `name` and the logic, and it shows up in
`seedface list`.
"""

from __future__ import annotations

import importlib
import pkgutil

from .base import SignalStrategy, Strategy  # noqa: F401


def registry() -> dict[str, type]:
    found = {}
    for mod in pkgutil.iter_modules(__path__):
        if mod.name.startswith("_") or mod.name == "base":
            continue
        module = importlib.import_module(f"{__name__}.{mod.name}")
        cls = getattr(module, "STRATEGY", None)
        if cls is not None:
            found[cls.name] = cls
    return dict(sorted(found.items()))


def get(name: str) -> type:
    reg = registry()
    if name not in reg:
        raise KeyError(f"Unknown strategy {name!r}. Available: {', '.join(reg)}")
    return reg[name]
