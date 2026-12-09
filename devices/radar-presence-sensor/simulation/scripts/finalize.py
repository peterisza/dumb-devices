"""Rebuild the presence report from runs already generated in _build."""
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
os.environ.setdefault("DD_SCH", str(PKG.parents[1]))
os.environ.setdefault("NGSPICE", "ngspice")

import dd
import dev_presence
import report
import runner

dd.LIBS = [str(PKG / "models" / name) for name in ("models.lib", "efuse_at8236.lib")]
_, source = runner.load_device(dev_presence.DEV)
work = PKG / "_build"
print(report.build(dev_presence, str(work), str(work / "package"), source))
