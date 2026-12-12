"""Standalone nominal U7 check. Use the actual U7 and divider from a generated deck."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def fixture(bridged):
    saved = ROOT / 'netlist' / 'S1_bus_surge_+500V_loadoff_pes.cir'
    parts = {s.split()[0]: s for s in saved.read_text().splitlines() if s.strip()}
    for line in ('RR54 VBUS UVLO 1e+06', 'RR55 UVLO RTN 100000', 'CC33 UVLO RTN 1e-10'):
        if parts[line.split()[0]] != line:
            raise ValueError(f'Check the generated divider, expected {line}')
    if not parts['XU7'].startswith('XU7 VBUS _24V PWR_EN EFUSE_FAULT 0 N_U7_10 UVLO RTN TPS26600 '):
        raise ValueError('Check generated U7 pins')
    circuit = '\n'.join(parts[k] for k in ('RR54', 'RR55', 'CC33', 'XU7', 'RR50'))
    bridge = 'Rbridge VBUS UVLO 1m' if bridged else ''
    return f"""U7 UVLO check with enable held high, 1 V/ms at the input
.include "{ROOT / 'models' / 'efuse_at8236.lib'}"
{circuit}
{bridge}
Venable PWR_EN 0 2.5
Rfault EFUSE_FAULT PWR_EN 100k
Rload _24V 0 1k
Cout _24V 0 3.5u
Vin VBUS 0 PWL(0 0 26m 26 27m 26 53m 0 79m -26 80m -26)
.options method=gear reltol=1e-4
.tran 1u 80m 0 2u
.control
set wr_singlescale
run
wrdata trace v(vbus) v(uvlo,rtn) v(rtn) v(xu7.uv)
quit
.endc
.end
"""


def check(bridged):
    with TemporaryDirectory() as work:
        path = Path(work)
        (path / 'test.cir').write_text(fixture(bridged))
        subprocess.run([os.environ.get('NGSPICE', 'ngspice'), '-b', 'test.cir'],
                       cwd=path, capture_output=True, check=True, timeout=60)
        rows = [tuple(map(float, s.split())) for s in (path / 'trace').read_text().splitlines()]
    assert rows[-1][0] >= 0.079999
    changes = [b[1] for a, b in zip(rows, rows[1:]) if (a[4] > 0.5) != (b[4] > 0.5)]
    assert len(changes) == 2, changes
    targets = (4, 3.725) if bridged else (13.09, 12.10)
    assert all(abs(a - b) < 0.025 for a, b in zip(changes, targets)), changes
    steady = next(r for r in rows if r[0] >= .0269)
    assert abs(steady[2] - 26 / (1 if bridged else 11)) < 0.001
    assert abs(rows[-1][2]) < 0.001 and abs(rows[-1][3] + 26) < 0.001
    print(('Bridged' if bridged else 'Fitted') +
          f' rising {changes[0]:.3f} V, falling {changes[1]:.3f} V, '
          f'UVLO-RTN at +26 V {steady[2]:.4f} V and at -26 V {rows[-1][2]:.4f} V')


if __name__ == '__main__':
    check(False)
    check(True)
