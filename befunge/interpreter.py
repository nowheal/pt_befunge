"""Поле, стек и команды Befunge-93."""

import operator
import random
from typing import BinaryIO, TextIO

WIDTH = 80
HEIGHT = 25
DIRECTIONS = {">": (1, 0), "<": (-1, 0), "^": (0, -1), "v": (0, 1)}
BINARY = {"+": operator.add, "-": operator.sub, "*": operator.mul,
          "/": operator.floordiv, "%": operator.mod, "`": operator.gt}


class BefungeError(ValueError):
    """Ошибка исходного текста или выполнения программы."""


def load_field(source: str) -> list[bytearray]:
    if not source.isascii():
        raise BefungeError("В исходном файле допустимы только символы ASCII.")
    lines = source.replace("\r\n", "\n").replace("\r", "\n").removesuffix("\n").split("\n")
    if len(lines) > HEIGHT or any(len(line) > WIDTH for line in lines):
        raise BefungeError("Программа выходит за границы поля 80×25.")
    field = [bytearray(b" " * WIDTH) for _ in range(HEIGHT)]
    for y, line in enumerate(lines):
        field[y][:len(line)] = line.encode("ascii")
    return field


class Input:
    """Чтение числа оставляет первый байт после него для следующей команды."""

    def __init__(self, stream: BinaryIO):
        self.stream = stream
        self.pending = b""

    def read_byte(self) -> bytes:
        if self.pending:
            byte = self.pending
            self.pending = b""
            return byte
        return self.stream.read(1)

    def read_integer(self) -> int | None:
        byte = self.read_byte()
        while byte.isspace():
            byte = self.read_byte()
        negative = byte == b"-"
        if byte in (b"+", b"-"):
            byte = self.read_byte()
        if not byte.isdigit():
            self.pending = byte
            return None
        value = 0
        while byte.isdigit():
            value = (10 * value + int(byte)) & 0xFFFFFFFF
            byte = self.read_byte()
        self.pending = byte
        return -value if negative else value


class Interpreter:
    def __init__(self, source: str, stdin: BinaryIO, stdout: BinaryIO, stderr: TextIO):
        self.field = load_field(source)
        self.init_state(Input(stdin), stdout, stderr)

    def init_state(self, reader: Input, stdout: BinaryIO, stderr: TextIO) -> None:
        self.input = reader
        self.stdout = stdout
        self.stderr = stderr
        self.stack: list[int] = []
        self.x, self.y = 0, 0
        self.direction = DIRECTIONS[">"]
        self.string_mode = False

    def pop(self) -> int:
        return self.stack.pop() if self.stack else 0

    def push(self, value: int) -> None:
        # Стек хранит знаковые 32-битные числа.
        self.stack.append((value + 2**31) % 2**32 - 2**31)

    def move(self) -> None:
        dx, dy = self.direction
        self.x = (self.x + dx) % WIDTH
        self.y = (self.y + dy) % HEIGHT

    def calculate(self, command: str) -> None:
        right = self.pop()
        left = self.pop()
        if command == "/" and right == 0:
            print(f"Введите результат {left} / 0: ", end="", file=self.stderr, flush=True)
            answer = self.input.read_integer()
            if answer is None:
                raise BefungeError("Для деления на ноль требуется целое число во входном потоке.")
            self.push(answer)
        elif command == "%" and right == 0:
            raise BefungeError("Нельзя вычислить остаток при делении на ноль.")
        else:
            self.push(BINARY[command](left, right))

    def access_field(self, command: str) -> None:
        y = self.pop()
        x = self.pop()
        inside = 0 <= x < WIDTH and 0 <= y < HEIGHT
        if command == "g":
            self.push(self.field[y][x] if inside else 0)
        else:
            value = self.pop()
            if inside:
                self.field[y][x] = value % 256

    def current(self):
        return self

    def cell(self) -> int:
        return self.field[self.y][self.x]

    def step(self) -> bool:
        """Выполняет одну клетку. Возвращает False при остановке."""
        if not self.execute(chr(self.cell())):
            return False
        self.move()
        return True

    def execute(self, command: str) -> bool:
        if command == '"':
            self.string_mode = not self.string_mode
        elif self.string_mode:
            self.push(ord(command))
        elif command == "@":
            return False
        elif "0" <= command <= "9":
            self.push(int(command))
        elif command in BINARY:
            self.calculate(command)
        elif command in DIRECTIONS:
            self.direction = DIRECTIONS[command]
        else:
            match command:
                case "!":
                    self.push(int(self.pop() == 0))
                case ":":
                    value = self.pop()
                    self.push(value)
                    self.push(value)
                case "\\":
                    top = self.pop()
                    second = self.pop()
                    self.push(top)
                    self.push(second)
                case "$":
                    self.pop()
                case "?":
                    self.direction = random.choice(tuple(DIRECTIONS.values()))
                case "_":
                    self.direction = DIRECTIONS[">" if self.pop() == 0 else "<"]
                case "|":
                    self.direction = DIRECTIONS["v" if self.pop() == 0 else "^"]
                case "#":
                    self.move()
                case "g" | "p":
                    self.access_field(command)
                case "&":
                    number = self.input.read_integer()
                    self.push(-1 if number is None else number)
                case "~":
                    byte = self.input.read_byte()
                    self.push(byte[0] if byte else -1)
                case "." | ",":
                    value = self.pop()
                    data = f"{value} ".encode("ascii") if command == "." else bytes([value % 256])
                    self.stdout.write(data)
                    self.stdout.flush()
        return True

    def run(self) -> None:
        while self.step():
            pass
