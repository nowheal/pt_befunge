from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]


def launch(*args, data=b""):
    return subprocess.run([sys.executable, *args], input=data, capture_output=True,
                          cwd=ROOT, timeout=5)


@pytest.mark.parametrize("entry", [("-m", "befunge"), ("main.py",)])
def test_batch(entry, tmp_path):
    program = tmp_path / "sum.bf"
    program.write_text("&&+.@", encoding="ascii")
    result = launch(*entry, str(program), data=b"17 25\n")
    assert (result.returncode, result.stdout, result.stderr) == (0, b"42 ", b"")


@pytest.mark.parametrize("flag", ["-h", "--help"])
def test_help(flag):
    result = launch("-m", "befunge", flag)
    assert result.returncode == 0
    assert b"Befunge-93" in result.stdout


