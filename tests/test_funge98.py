from io import BytesIO, StringIO

import pytest

from befunge.funge98 import Funge98
from befunge.interpreter import BefungeError


def machine(source, data=b""):
    return Funge98(source, BytesIO(data), BytesIO(), StringIO(), "test.b98")


def run(source, data=b""):
    vm = machine(source, data)
    output = vm.queue[0].stdout
    for _ in range(500):
        if not vm.step():
            return output.getvalue()
    pytest.fail("Программа не завершилась за 500 шагов")


@pytest.mark.parametrize("source, expected", [
    ("abcdef..... .@", b"15 14 13 12 11 10 "),
    ("10/.20%.@", b"0 0 "),
    (" ;ignored@;z   2j789.@", b"9 "),
    ("3k ;123; 4...@", b"4 4 4 "),
    ("0k@2.@", b"2 "),
    ("1k@9.@", b""),
    ("123n.@", b"0 "),
    ("'Q,@", b"Q"),
    ('"Z   A",,,@', b"A Z"),
    ("'Asx30g,@", b"A"),
    ("ff*2*01-0p01-0g.@", b"450 "),
    (" " * 120 + "a.@", b"10 "),
    ("v" + "\r\n" * 30 + ">.@", b"0 "),
    ("r@.4", b"4 "),
    ("[\n@\n.\n3", b"3 "),
    ("10x7.@", b"7 "),
    ("12w\n  @\n  .\n  4", b"4 "),
    ("21w\n  6\n  .\n  @", b"6 "),
    ("11w8.@", b"8 "),
    ("122{+1}.@", b"3 "),
    ("0{00g,0}@", b"0"),
    ("80{01-}.@", b"0 "),
    ("0{701-u1u.0}@", b"7 "),
    ("1y.2y.7y.8y.@", b"1 4 2 0 "),
    ("0y.@", b"1 "),
    ("99*y.@", b"0 "),
    ("t1.@@.2", b"2 1 "),
    ("t8y.@@.y8", b"1 0 "),
    ("t   ;comment;1.@@.2", b"2 1 "),
    ("t@ @.3", b"3 "),
])
def test_program(source, expected):
    assert run(source) == expected


def test_input():
    assert run("&.~,@", b"42X") == b"42 X"


@pytest.mark.parametrize("source", ["u", "}", "(", "A", "i", "o", "=", "é", "&", "~"])
def test_reflection(source):
    vm = machine(source + "@")
    vm.step()
    assert vm.current().direction == (-1, 0)


def test_negative_iterations():
    vm = machine("k@")
    vm.current().push(-1)
    vm.step()
    assert vm.current().direction == (-1, 0)


@pytest.mark.parametrize("source", ["", ";comment;", "  \n@"])
def test_no_instruction(source):
    with pytest.raises(BefungeError):
        machine(source).step()


def test_flying_wrap():
    space = machine("1   2\n\n3   4").space
    assert space.move(4, 2, (2, 1), 1) == (0, 0)
    assert space.move(0, 0, (-2, -1), 1) == (4, 2)
    assert space.move(0, 0, (0, 0), 1) == (0, 0)
    space.write(-10, -5, 65)
    assert space.move(0, 0, (2, 1), -5) == (-10, -5)
    space.write(-10, -5, 32)
    assert space.bounds() == (0, 0, 4, 2)


def test_split_copies_stacks_and_shares_space():
    vm = machine('t1@@2')
    parent = vm.current()
    parent.stack = [7]
    parent.lower = [[6]]
    parent.extensions = {"I": ["ROMA"]}
    vm.step()
    child = vm.current()
    child.stack.clear()
    child.lower[0].clear()
    child.extensions["I"].clear()
    child.space.write(100, 100, 1234)
    assert parent.stack == [7]
    assert parent.lower == [[6]]
    assert parent.extensions == {"I": ["ROMA"]}
    assert parent.space.read(100, 100) == 1234


def test_quit_all():
    vm = machine("t9.q@q4")
    vm.run()
    assert not vm.queue
    assert vm.exit_code == 4


def test_negative_block_size():
    vm = machine("01-{@")
    for _ in range(4):
        vm.step()
    assert vm.current().lower == [[0, 0, 0]]


def load(name):
    return f'"{name[::-1]}"4($$'


@pytest.mark.parametrize("name, program, expected", [
    ("ROMA", "IVXLCDM.......", b"1000 500 100 50 10 5 1 "),
    ("BOOL", "63A.63O.63X.0N.", b"2 7 5 -1 "),
    ("MODU", "07-3M.07-3R.07-03-U.10M.", b"2 -1 2 0 "),
    ("REFC", "23RD..", b"3 2 "),
    ("HRTI", "G0`.MT0`$ES0`$", b"1 "),
    ("FRTH", "12OD....", b"3 1 2 1 "),
    ("FRTH", "123R...1231L...1231P.", b"1 3 2 2 3 1 2 "),
    ("FRTH", "1202-L...", b"1 0 2 "),
    ("JSTR", '"BA"10012P10012G,,.', b"AB0 "),
    ("LONG", "2E3EAP", b"5 "),
    ("LONG", '0"321"ZNBP', b"123 "),
    ("LONG", "7E2EDP7E2EOP2E3L1RP", b"3 1 8 "),
    ("LONG", "2E3EMP3E4ESP", b"6 -1 "),
    ("FPSP", "9FQI.2F3FAP", b"3 5 "),
    ("FPSP", '0"5.2"R2FMI.', b"5 "),
])
def test_fingerprints(name, program, expected):
    assert run(load(name) + program + "@") == expected


def test_load_result_and_unload():
    assert run('"AMOR"4(..@') == b"1 1380928833 "
    assert run(load("ROMA") + '"LOOB"4(63X.)X.@') == b"5 10 "


@pytest.mark.parametrize("name, prefix, command", [
    ("NULL", "", "Z"), ("REFC", "9", "D"), ("HRTI", "", "T"),
    ("FRTH", "01-", "P"), ("FPSP", "1F0F", "D"),
])
def test_extension_reflects(name, prefix, command):
    vm = machine(load(name) + prefix + command + "@")
    for _ in range(len(load(name) + prefix) + 1):
        vm.step()
    assert vm.current().direction == (-1, 0)


def test_decimal_skips_text_and_stops_before_overflow():
    assert run("&.&.~,@", b"abc21474836478X") == b"2147483647 8 X"


def test_invalid_fingerprint():
    vm = machine('"XXXX"4(@')
    for _ in range(8):
        vm.step()
    assert vm.current().direction == (-1, 0)
    assert not vm.current().extensions


def test_null_overrides_roman_numerals():
    vm = machine(load("ROMA") + load("NULL") + "I@")
    for _ in range(len(load("ROMA") + load("NULL")) + 1):
        vm.step()
    assert vm.current().direction == (-1, 0)
    assert vm.current().stack == []


def test_long_negative_division():
    assert run(load("LONG") + "7EN2EDP@") == b"-3 "


def test_step_after_stop():
    vm = machine("@")
    assert vm.step() is False
    assert vm.step() is False
    vm.run()


def test_deep_iteration():
    depth = 1200
    vm = machine("1" * depth + "k" * depth + "7.@")
    output = vm.current().stdout
    for _ in range(depth + 3):
        if not vm.step():
            break
    assert not vm.queue
    assert output.getvalue() == b"7 "


def test_nested_iteration_order():
    assert run("12kk34...@") == b"4 4 4 "


def test_store_beyond_edge():
    vm = machine("'As")
    vm.step()
    vm.step()
    assert vm.space.read(3, 0) == ord("A")
    assert vm.space.read(0, 0) == ord("'")
    assert vm.current().x == 0


def test_wrap_after_erasing_last_cell():
    # После p правая граница сдвигается на одну клетку влево.
    vm = machine("84*50p")
    for _ in range(6):
        vm.step()
    assert vm.space.bounds() == (0, 0, 4, 0)
    assert vm.current().x == 0


def test_skip_long_comment_and_sparse_cells():
    assert run(";" + "@" * 100 + ";7.@") == b"7 "
    space = machine("@").space
    space.write(-10**9, 0, ord("1"))
    assert space.next_cell(-1, 0, (-1, 0)) == (-10**9, 0)
    assert space.next_cell(1, 0, (1, 0)) == (-10**9, 0)
    assert space.next_cell(-10**9, 0, (1, 0)) == (0, 0)


def test_sysinfo_large_width_stays_in_one_cell():
    # Границы от -1 до 2147483647. Ширина в y занимает одну знаковую клетку.
    source = "101-0p1&0p" + load("FPSP") + "0y" + "$" * 18
    assert run(source + ".@", b"2147483647\n") == b"-2147483648 "
    assert run(source + "I.@", b"2147483647\n") == b"0 "


def test_forth_roll_pads_missing_cells():
    assert run(load("FRTH") + "1aLD.@", b"") == b"11 "
    assert run(load("FRTH") + "1234LD......@") == b"5 0 3 2 1 0 "
