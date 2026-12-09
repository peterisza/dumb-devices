"""Run self-contained auxiliary benches using the shared channel models."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LEGACY = ROOT / 'archive/test-bus-controller/simulation/scripts'
sys.path.insert(0, str(LEGACY))
sys.path.insert(0, str(HERE.parent))

from circuit import MODEL_FILES
from dd import read_raw


def simulator_version():
    executable = shutil.which('ngspice')
    if not executable:
        raise FileNotFoundError('ngspice is required')
    report = subprocess.check_output([executable, '--version'], text=True)
    return next(line.strip('* ') for line in report.splitlines() if 'Circuit level simulation program' in line)


def model_sources():
    paths = (HERE.parent / 'circuit.py', *map(Path, MODEL_FILES))
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def simulate(title, lines, signals, stop, step, max_step, target, *, method='gear'):
    """Keep the input deck and return sampled named vectors from ngspice."""
    controls = [
        f'.options method={method} reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=60 chgtol=1e-15 savecurrents',
        f'.tran {step:g} {stop:g} 0 {max_step:g}',
        '.control', 'set filetype=binary', 'run',
        f'write run.raw {" ".join(signals)}', 'quit', '.endc', '.end',
    ]
    models = [Path(model).read_text() for model in MODEL_FILES]
    deck = '\n'.join([f'* {title}', *models, *lines, *controls, ''])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(deck)
    with TemporaryDirectory(prefix='bus-spice-') as name:
        temp = Path(name)
        result = subprocess.run(['ngspice', '-b', str(target.resolve())], cwd=temp,
                                capture_output=True, text=True, timeout=120)
        log = result.stdout + result.stderr
        raw = temp / 'run.raw'
        if result.returncode or not raw.exists() or 'Timestep too small' in log or 'simulation(s) aborted' in log:
            raise RuntimeError(f'{title}\n{log[-4000:]}')
        data = read_raw(raw)
    if not len(data['time']) or data['time'][-1] < stop - step:
        raise RuntimeError(f'{title}: incomplete transient')
    return data
