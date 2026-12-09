import os, sys, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('DD_SCH', os.path.dirname(os.path.dirname(PKG)))
import dd
dd.LIBS = [os.path.join(PKG, 'models', 'models.lib'), os.path.join(PKG, 'models', 'efuse_at8236.lib')]
import runner
mod = importlib.import_module('dev_input')
runner.run_tests(mod, os.path.join(PKG, '_build'), only=sys.argv[1:] or None)
