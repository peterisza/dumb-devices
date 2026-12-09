import os, sys, shutil, glob
HERE = os.path.dirname(os.path.abspath(__file__)); PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('DD_SCH', os.path.dirname(os.path.dirname(PKG)))
os.environ.setdefault('NGSPICE', 'ngspice')
import dd, runner, report
dd.LIBS = [os.path.join(PKG, 'models', 'models.lib'), os.path.join(PKG, 'models', 'efuse_at8236.lib')]
import dev_input as mod
INTRO = open(os.path.join(HERE, 'intro.md')).read().strip()
comps, src = runner.load_device(mod.DEV)
out = os.path.join(PKG, '_build', 'package')
print(report.build(mod, os.path.join(PKG, '_build'), out, src, intro=INTRO))
# emission study
heading = '## Emission of the pull-up switching (`emc/`)'
with open(os.path.join(PKG, 'README.md')) as source:
    _, marker, emission = source.read().partition(heading)
if marker:
    if not emission.lstrip().startswith('The emission study'):
        emission = '\n\nThe emission study was run on 2026-11-30. Its original waveforms and receiver analysis are included below.\n' + emission
    with open(os.path.join(out, 'README.md'), 'a') as result:
        result.write('\n' + heading + emission)
os.makedirs(os.path.join(out, 'emc'), exist_ok=True)
for f in glob.glob(os.path.join(PKG, 'emc', '*')):
    shutil.copy(f, os.path.join(out, 'emc'))
for f in ('emc.py', 'emc_report.py', 'receiver.py', 'run_input.py', 'make_package.py', 'intro.md', 'dev_input.py'):
    shutil.copy(os.path.join(HERE, f), os.path.join(out, 'scripts', f))
