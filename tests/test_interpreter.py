from io import BytesIO, StringIO

import pytest

from befunge.interpreter import BefungeError, Interpreter, load_field


def machine(source, data=b""):
    return Interpreter(source, BytesIO(data), BytesIO(), StringIO())


def output(source, data=b""):
    vm = machine(source, data)
    # Ограничение относится только к тесту, чтобы ошибка перехода не повесила pytest.
    for _ in range(10_000):
        if not vm.step():
            return vm.stdout.getvalue()
    pytest.fail("Программа не завершилась за 10 000 шагов")


@pytest.mark.parametrize(("source", "expected"), [
    ("9876543210..........@", b"0 1 2 3 4 5 6 7 8 9 "),
    ("23+.@", b"5 "), ("27-.@", b"-5 "), ("46*.@", b"24 "),
    ("72/.@", b"3 "), ("07-2/.@", b"-4 "), ("702-/.@", b"-4 "),
    ("72%.@", b"1 "), ("07-2%.@", b"1 "), ("702-%.@", b"-1 "),
    ("00`.@", b"0 "), ("21`.@", b"1 "), ("12`.@", b"0 "),
    ("0!1!..@", b"0 1 "), ("4:..@", b"4 4 "),
    ("23$.@", b"2 "), (".@", b"0 "),
    ("#@3.@", b"3 "), ("@1.", b""),
    ('"@  +",,,,@', b"+  @"), ("1a.tq2.@", b"1 2 "),
    ('"A"01p01g,@', b"A"), ('"@"60p1.9.@', b""),
    ("01-0g.@", b"0 "), ("901-0p.@", b"0 "),
])
def test_commands(source, expected):
    assert output(source) == expected


@pytest.mark.parametrize(("source", "expected"), [
    (">", (0, 7)), ("<", (79, 7)), ("^", (4, 24)), ("v", (4, 0)),
])
def test_crossing_edges(source, expected):
    vm = machine("")
    vm.x, vm.y = {">": (79, 7), "<": (0, 7), "^": (4, 0), "v": (4, 24)}[source]
    vm.field[vm.y][vm.x] = ord(source)
    vm.step()
    assert (vm.x, vm.y) == expected


@pytest.mark.parametrize(("direction", "expected"), [
    ((1, 0), (1, 0)), ((-1, 0), (79, 0)),
    ((0, -1), (0, 24)), ((0, 1), (0, 1)),
])
def test_random_direction(monkeypatch, direction, expected):
    def choose(options):
        assert direction in options
        return direction

    monkeypatch.setattr("befunge.interpreter.random.choice", choose)
    vm = machine("?")
    vm.step()
    assert (vm.x, vm.y) == expected


def test_bridge_across_left_edge():
    assert output("<@.8" + " " * 74 + "@#") == b"8 "


@pytest.mark.parametrize(("command", "value", "position"), [
    ("_", 0, (1, 0)), ("_", 1, (79, 0)), ("|", 0, (0, 1)), ("|", -3, (0, 24)),
])
def test_conditional_direction(command, value, position):
    vm = machine(command)
    vm.push(value)
    vm.step()
    assert (vm.x, vm.y) == position
    assert vm.stack == []


@pytest.mark.parametrize(("source", "data", "expected"), [
    ("&.~,@", b"  -12X", b"-12 X"), ("&.~,@", b"+42 ", b"42  "),
    ("~.~.@", b"\n", b"10 -1 "), ("&.@", b"", b"-1 "),
    ("&.~,@", b"x", b"-1 x"), ("&,@", b"255", b"\xff"),
    ("10/.@", b"-7", b"-7 "),
    ("&1+.@", b"2147483647", b"-2147483648 "),
])
def test_input_output(source, data, expected):
    assert output(source, data) == expected


@pytest.mark.parametrize(("source", "message"), [
    ("10%.@", "остаток"), ("10/.@", "целое число"),
])
def test_arithmetic_errors(source, message):
    with pytest.raises(BefungeError, match=message):
        output(source)


def test_load_field_preserves_layout():
    field = load_field("  A\r\n\r\n B\r\n")
    assert len(field) == 25
    assert all(len(row) == 80 for row in field)
    assert field[0][:3] == b"  A"
    assert field[1] == b" " * 80
    assert field[2][:3] == b" B "


def test_full_size():
    field = load_field(("x" * 80 + "\n") * 25)
    assert field[24][79] == ord("x")


@pytest.mark.parametrize("source", ["@" * 81, "@\n" * 26, "я"])
def test_invalid_source(source):
    with pytest.raises(BefungeError):
        load_field(source)


def test_factorial():
    assert output("&>:1-:v v *_$.@\n ^    _$>\\:^", b"5") == b"120 "


def test_hello_world():
    assert output('"!dlroW olleH">:#,_@') == b"Hello World!"
