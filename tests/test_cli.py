import os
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


@pytest.mark.parametrize("flags", [(), ("--funge98",)])
@pytest.mark.parametrize("source", ["1.@", '"A",@'])
def test_closed_stdout(tmp_path, flags, source):
    program = tmp_path / "print.bf"
    program.write_text(source, encoding="ascii")
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, "wb") as pipe:
        result = subprocess.run(
            [sys.executable, "-m", "befunge", *flags, str(program)],
            cwd=ROOT, stdout=pipe, stderr=subprocess.PIPE, timeout=5,
        )
    assert result.returncode == 1
    assert result.stderr.decode().splitlines() == ["Ошибка: канал вывода закрыт."]


def test_debug_steps_and_breakpoints(tmp_path):
    program = tmp_path / "add.bf"
    program.write_text("23+.@", encoding="ascii")
    result = launch("-m", "befunge", "--debug", str(program),
                    data=b"\nb 2 0\nb 2 0\nb 3 0\nc\nc\n")
    log = result.stderr.decode()
    assert result.returncode == 0
    assert result.stdout == b"5 "
    assert "(1, 0) '3' направление > стек [2]" in log
    assert "(2, 0)" not in log
    assert "(3, 0) '.' направление > стек [5]" in log


@pytest.mark.parametrize("stop", [b"q\n", b""])
def test_debug_invalid_commands_and_stop(tmp_path, stop):
    program = tmp_path / "stop.bf"
    program.write_text("1.@", encoding="ascii")
    result = launch("main.py", "--debug", str(program), data=b"x\nb 80 0\n" + stop)
    assert result.returncode == 0
    assert result.stdout == b""
    assert "Неизвестная команда" in result.stderr.decode()
    assert "Нужны координаты" in result.stderr.decode()


def test_debug_funge98(tmp_path):
    program = tmp_path / "split.b98"
    program.write_text("t1.@@.2", encoding="ascii")
    result = launch("main.py", "--funge98", "--debug", str(program),
                    data=b"b 6 0\nc\nc\n")
    assert result.returncode == 0
    assert result.stdout == b"2 1 "
    assert "IP 1 (6, 0)" in result.stderr.decode()


def test_exit_code_funge98(tmp_path):
    program = tmp_path / "exit.b98"
    program.write_text("7q", encoding="ascii")
    assert launch("-m", "befunge", "--funge98", str(program)).returncode == 7


@pytest.mark.parametrize("data", [b"\xff", b"@" * 81])
def test_invalid_befunge93_file(tmp_path, data):
    program = tmp_path / "bad.bf"
    program.write_bytes(data)
    result = launch("main.py", str(program))
    assert result.returncode == 1
    assert result.stderr.decode().startswith("Ошибка:")
    assert b"Traceback" not in result.stderr


@pytest.mark.parametrize("flags", [(), ("--funge98",)])
@pytest.mark.parametrize("source, data, expected", [
    ("&&+.@", b"\n17 25\n\nc\n", b"42 "),
    ("~,@", b"\nX\nq\n", b""),
    ("~,~,@", b"\nAB\nc\n", b"AB"),
])
def test_debug_keeps_program_input(tmp_path, flags, source, data, expected):
    program = tmp_path / "input.bf"
    program.write_text(source, encoding="ascii")
    result = launch("main.py", "--debug", *flags, str(program), data=data)
    assert result.returncode == 0
    assert result.stdout == expected
    assert "Неизвестная команда" not in result.stderr.decode()
