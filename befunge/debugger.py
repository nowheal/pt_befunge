"""Консольная отладка Befunge."""

from io import BytesIO

from .funge98 import Funge98
from .interpreter import DIRECTIONS, HEIGHT, WIDTH, Interpreter


class ProgramInput:
    """Сохраняет остаток строки программы между командами отладчика."""

    def __init__(self, console):
        self.console = console
        self.line = BytesIO()

    def read(self, size):
        data = self.line.read(size)
        if not data:
            self.line = BytesIO(self.console.readline())
            data = self.line.read(size)
        return data


def debug(vm: Interpreter | Funge98) -> None:
    reader = vm.current().input
    console = reader.stream
    reader.stream = ProgramInput(console)
    try:
        debug_loop(vm, console)
    finally:
        reader.stream = console


def debug_loop(vm, console):
    breakpoints = set()
    running = False
    print("Enter — шаг, c — продолжить, b X Y — поставить или снять точку, q — выйти.",
          file=vm.stderr)
    while True:
        ip = vm.current()
        if not running or (ip.x, ip.y) in breakpoints:
            running = False
            value = ip.cell()
            command = chr(value) if 0 <= value < 128 else value
            label = f"IP {ip.id} " if isinstance(vm, Funge98) else ""
            arrow = next((k for k, v in DIRECTIONS.items() if v == ip.direction), ip.direction)
            print(f"{label}({ip.x}, {ip.y}) {command!r} направление {arrow} "
                  f"стек {ip.stack} > ", end="", file=vm.stderr, flush=True)
            line = console.readline()
            if not line:
                return
            args = line.split()
            if args == [b"q"]:
                return
            if args == [b"c"]:
                running = True
            elif len(args) == 3 and args[0] == b"b":
                try:
                    x, y = int(args[1]), int(args[2])
                    if isinstance(vm, Interpreter) and not (0 <= x < WIDTH and 0 <= y < HEIGHT):
                        raise ValueError
                except ValueError:
                    print("Нужны координаты X и Y в пределах поля.", file=vm.stderr)
                    continue
                if (x, y) in breakpoints:
                    breakpoints.remove((x, y))
                    print("Точка снята.", file=vm.stderr)
                else:
                    breakpoints.add((x, y))
                    print("Точка установлена.", file=vm.stderr)
                continue
            elif args:
                print("Неизвестная команда отладчика.", file=vm.stderr)
                continue
        if not vm.step():
            return
