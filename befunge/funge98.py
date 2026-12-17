"""Двумерный Funge-98 с общей памятью и очередью указателей."""

from collections import deque
from copy import copy
from datetime import datetime
import os

from . import fingerprints
from .interpreter import BINARY, DIRECTIONS, BefungeError, Interpreter, Input
from .space import Space


class Input98(Input):
    def read_integer(self):
        byte = self.read_byte()
        while byte and not byte.isdigit():
            byte = self.read_byte()
        if not byte:
            return None
        value = 0
        while byte.isdigit():
            candidate = value * 10 + int(byte)
            if candidate > 2**31 - 1:
                break
            value = candidate
            byte = self.read_byte()
        self.pending = byte
        return value


class Funge98:
    def __init__(self, source, stdin, stdout, stderr, filename=""):
        self.space = Space(source)
        self.filename = filename
        self.stderr = stderr
        self.references = []
        self.exit_code = 0
        self.next_id = 1
        self.queue = deque([Pointer(self, stdin, stdout, stderr)])

    def current(self):
        ip = self.queue[0]
        ip.skip()
        return ip

    def step(self):
        if not self.queue:
            return False
        ip = self.current()
        self.queue.popleft()
        if ip.execute_cell(ip.cell()):
            ip.move()
            self.queue.append(ip)
        return bool(self.queue)

    def run(self):
        while self.step():
            pass


class Pointer(Interpreter):
    def __init__(self, machine, stdin, stdout, stderr):
        self.init_state(Input98(stdin), stdout, stderr)
        self.machine = machine
        self.space = machine.space
        self.id = 0
        self.offset = (0, 0)
        self.lower = []
        self.extensions = {}
        self.mark = None

    def split(self):
        # Поле, ввод и вывод общие. Изменения стеков остаются у своего указателя.
        child = copy(self)
        child.id = self.machine.next_id
        self.machine.next_id += 1
        child.stack = self.stack.copy()
        child.lower = [stack.copy() for stack in self.lower]
        child.extensions = {key: items.copy() for key, items in self.extensions.items()}
        child.mark = None
        child.reverse()
        child.move()
        self.machine.queue.append(child)

    def cell(self):
        return self.space.read(self.x, self.y)

    def move(self, steps=1):
        self.x, self.y = self.space.move(self.x, self.y, self.direction, steps)

    def reverse(self):
        dx, dy = self.direction
        self.direction = -dx, -dy

    def skip(self):
        if self.string_mode:
            return
        seen = set()
        while self.cell() in (32, 59):
            if (self.x, self.y) in seen:
                raise BefungeError("Указатель зациклился на пробелах или комментариях.")
            seen.add((self.x, self.y))
            if self.cell() == 59:  # Между двумя ; находится комментарий.
                self.x, self.y = self.space.next_cell(self.x, self.y, self.direction, 59)
                self.move()
            else:
                self.x, self.y = self.space.next_cell(self.x, self.y, self.direction)

    def vector(self):
        y, x = self.pop(), self.pop()
        return x, y

    def address(self):
        x, y = self.vector()
        return x + self.offset[0], y + self.offset[1]

    def access_field(self, command):
        x, y = self.address()
        if command == "g":
            self.push(self.space.read(x, y))
        else:
            self.space.write(x, y, self.pop())

    def block(self, command):
        if command != "{" and not self.lower:
            self.reverse()
            return
        n = self.pop()
        if command == "{":
            values = [self.pop() for _ in range(max(n, 0))]
            if n < 0:
                self.stack.extend([0] * -n)
            for coordinate in self.offset:
                self.push(coordinate)
            self.lower.append(self.stack)
            self.stack = values[::-1]
            dx, dy = self.direction
            self.offset = self.x + dx, self.y + dy
        elif command == "}":
            values = [self.pop() for _ in range(max(n, 0))]
            self.stack = self.lower.pop()
            self.offset = self.vector()
            if n < 0:
                del self.stack[n:]
            self.stack.extend(reversed(values))
        else:
            source, target = self.lower[-1], self.stack
            if n < 0:
                source, target = target, source
            for _ in range(abs(n)):
                target.append(source.pop() if source else 0)

    def info(self):
        index = self.pop()
        left, top, right, bottom = self.space.bounds()
        now = datetime.now()
        date = (now.year - 1900) * 65536 + now.month * 256 + now.day
        clock = now.hour * 65536 + now.minute * 256 + now.second
        # Порядок чтения с вершины стека. У вектора сначала снимается Y.
        data = [1, 4, 0, 10, 0, ord(os.sep), 2, self.id, 0,
                self.y, self.x, *reversed(self.direction), *reversed(self.offset),
                top, left, bottom - top, right - left, date, clock,
                len(self.lower) + 1, len(self.stack)]
        data.extend(map(len, reversed(self.lower)))
        # Программе доступно имя файла и пустое окружение.
        data.extend(os.fsencode(self.machine.filename))
        data.extend([0, 0, 0, 0])
        if index <= 0:
            for value in reversed(data):
                self.push(value)
        elif index <= len(data):
            self.push(data[index - 1])
        else:
            depth = index - len(data)
            self.push(self.stack[-depth] if depth <= len(self.stack) else 0)

    def execute_cell(self, value):
        # Вложенные k выполняются за один ход без рекурсии Python.
        pending = [(value, 1)]
        while pending:
            instruction, count = pending.pop()
            if count > 1:
                pending.append((instruction, count - 1))
            if instruction == ord("k") and not self.string_mode:
                repeats = self.pop()
                if repeats < 0:
                    self.reverse()
                    continue
                self.move()
                self.skip()
                if repeats:
                    pending.append((self.cell(), repeats))
            elif not self.execute_one(instruction):
                return False
        return True

    def execute_one(self, value):
        if self.string_mode and value != 34:
            self.push(value)
            if value == 32:
                self.x, self.y = self.space.next_cell(self.x, self.y, self.direction)
                self.move(-1)
            return True

        if not 0 <= value < 128:
            self.reverse()
            return True
        cmd = chr(value)
        if cmd in "/%" and (not self.stack or self.stack[-1] == 0):
            self.pop()
            self.pop()
            self.push(0)
        elif cmd in "&~":
            if cmd == "&":
                number = self.input.read_integer()
            else:
                byte = self.input.read_byte()
                number = byte[0] if byte else None
            if number is None:
                self.reverse()
            else:
                self.push(number)
        elif cmd in BINARY or cmd in DIRECTIONS or cmd in '"@0123456789!:\\$?_|#gp.,':
            return super().execute(cmd)
        elif cmd in "abcdef":
            self.push(int(cmd, 16))
        elif cmd in "[]w":
            if cmd == "w":
                b, a = self.pop(), self.pop()
                if a == b:
                    return True
                cmd = "[" if a < b else "]"
            dx, dy = self.direction
            self.direction = (dy, -dx) if cmd == "[" else (-dy, dx)
        elif cmd == "x":
            self.direction = self.vector()
        elif cmd == "j":
            self.move(self.pop())
        elif cmd == "'":
            self.move()
            self.push(self.cell())
        elif cmd == "s":
            # Запись может расширить поле. Переход через край нужен после неё.
            dx, dy = self.direction
            self.x += dx
            self.y += dy
            self.space.write(self.x, self.y, self.pop())
        elif cmd == "n":
            self.stack.clear()
        elif cmd in "{}u":
            self.block(cmd)
        elif cmd == "y":
            self.info()
        elif cmd == "t":
            self.split()
        elif cmd == "q":
            self.machine.exit_code = self.pop()
            self.machine.queue.clear()
            return False
        elif cmd in "()":
            fingerprints.change(self, cmd)
        elif "A" <= cmd <= "Z" and self.extensions.get(cmd):
            fingerprints.execute(self, cmd)
        elif cmd != "z":
            self.reverse()
        return True
