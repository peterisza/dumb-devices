import os, sys, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('DD_SCH', os.path.dirname(os.path.dirname(PKG)))
os.environ.setdefault('NGSPICE', '/tmp/claude-0/-home-claude/dfdc7536-74fc-5500-99ca-f6eee64ea4ff/scratchpad/ngs/bin/ngspice')
import dd
dd.NGSPICE = os.environ['NGSPICE']
dd.LIBS = [os.path.join(PKG, 'models', 'models.lib'), os.path.join(PKG, 'models', 'efuse_at8236.lib')]
import runner
mod = importlib.import_module('dev_iso010')
runner.run_tests(mod, os.path.join(PKG, '_build'), only=sys.argv[1:] or None)
