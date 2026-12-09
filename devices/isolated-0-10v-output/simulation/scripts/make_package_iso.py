import os, sys, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('DD_SCH', os.path.dirname(os.path.dirname(PKG)))
os.environ.setdefault('NGSPICE', 'ngspice')
import dd, runner, report
dd.LIBS = [os.path.join(PKG, 'models', 'models.lib'), os.path.join(PKG, 'models', 'efuse_at8236.lib')]
import dev_iso010 as mod
INTRO = open(os.path.join(HERE, 'intro.md')).read().strip()
comps, src = runner.load_device(mod.DEV)
out = os.path.join(PKG, '_build', 'package')
print(report.build(mod, os.path.join(PKG, '_build'), out, src, intro=INTRO))
for f in ('run_iso.py', 'make_package_iso.py', 'intro.md', 'dev_iso010.py'):
    shutil.copy(os.path.join(HERE, f), os.path.join(out, 'scripts', f))
