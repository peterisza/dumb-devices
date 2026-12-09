"""Replay the stock LED stress checks with the firmware's open-drain TX_OFF."""
import importlib
import os
import subprocess
import sys
import tempfile

from compare import BOARDS, DEVICES, HERE, write


def check(watts):
    name = BOARDS[watts]
    sim = DEVICES / name / "simulation"
    sys.path.insert(0, str(sim / "scripts"))
    os.environ["DD_SCH"] = str(DEVICES)
    os.environ.setdefault("NGSPICE", "ngspice")
    import dd, runner
    dd.LIBS = [str(sim / "models" / p) for p in ("models.lib", "efuse_at8236.lib")]
    board = importlib.import_module("dev_" + name.split("-")[0].lower())
    inv, off = ("11", "13") if watts == "8" else ("1", "2")
    for test in board.TESTS:
        if test["group"] not in ("S2", "M2"):
            continue
        pins = test["cfg"]["mcu"]
        pins[off] = f"OD:({pins[inv]}) < 2.5"
        if test["group"] == "M2" or test["id"].endswith("_tx"):
            test.setdefault("ics", {})["DATA"] = 0.5
    with tempfile.TemporaryDirectory() as tmp:
        runs, _ = runner.run_tests(board, tmp, only=["S2", "M2"])
        assert len(runs) == 6
        for case, run in runs.items():
            for row in run["rows"]:
                if row["verdict"] in ("FAIL", "MARGINAL") or row["ref"] == "Q6":
                    yield dict(case=case, **row)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        write(HERE / f"tx-{sys.argv[1]}w.csv", check(sys.argv[1]))
    else:
        for watts in BOARDS:
            subprocess.run([sys.executable, "-B", __file__, watts], check=True)
