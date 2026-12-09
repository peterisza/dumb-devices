"""Regenerate this simulation folder from the device schematic (needs ngspice on PATH or NGSPICE=...).
Usage: python3 scripts/run.py [test-id prefixes]"""
import os, sys, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('DD_SCH', os.path.dirname(os.path.dirname(PKG)))
os.environ.setdefault('NGSPICE', 'ngspice')
import dd
dd.LIBS = [os.path.join(PKG, 'models', 'models.lib'), os.path.join(PKG, 'models', 'efuse_at8236.lib')]
import runner, report
mod = importlib.import_module('dev_presence')
work = os.path.join(PKG, '_build')
res, src = runner.run_tests(mod, work, only=sys.argv[1:] or None)
print(report.build(mod, work, os.path.join(work, 'package'), src))
print('New package written to', os.path.join(work, 'package'), '- compare it with this folder, then copy it over')
