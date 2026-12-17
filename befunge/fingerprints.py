"""Расширения Befunge-98. Одна буква может иметь несколько значений."""

import math
import operator
import string
import struct
import time

ROMAN = dict(I=1, V=5, X=10, L=50, C=100, D=500, M=1000)
LETTERS = {
    "ROMA": ROMAN, "BOOL": "ANOX", "MODU": "MUR", "NULL": string.ascii_uppercase,
    "REFC": "RD", "HRTI": "EGMST", "FRTH": "DLOPR", "JSTR": "PG",
    "LONG": "ABDELMNOPRSZ", "FPSP": "ABCDEFGHIKLMNPQRSTVXY",
}
CODES = {int.from_bytes(name.encode(), "big"): name for name in LETTERS}


def change(ip, cmd):
    count = ip.pop()
    code = 0
    available = min(count, len(ip.stack))
    for _ in range(available):
        code = (code * 256 + ip.pop()) & 0xFFFFFFFF
    if count <= 0 or count > available or code not in CODES:
        ip.reverse()
        return
    name = CODES[code]
    for letter in LETTERS[name]:
        meanings = ip.extensions.setdefault(letter, [])
        if cmd == "(":
            meanings.append(name)
        elif meanings:
            meanings.pop()
    if cmd == "(":
        ip.push(code)
        ip.push(1)


def timer(ip, cmd):
    if cmd == "G":
        ip.push(math.ceil(time.get_clock_info("monotonic").resolution * 1_000_000))
    elif cmd == "M":
        ip.mark = time.monotonic_ns()
    elif cmd == "E":
        ip.mark = None
    elif cmd == "S":
        ip.push(time.time_ns() // 1000 % 1_000_000)
    elif ip.mark is None:
        ip.reverse()
    else:
        ip.push((time.monotonic_ns() - ip.mark) // 1000)


def forth(ip, cmd):
    stack = ip.stack
    if cmd == "D":
        ip.push(len(stack))
    elif cmd == "O":
        ip.push(stack[-2] if len(stack) >= 2 else 0)
    elif cmd == "P":
        n = ip.pop()
        if n < 0:
            ip.reverse()
        else:
            ip.push(stack[-1-n] if n < len(stack) else 0)
    else:
        n = 2 if cmd == "R" else ip.pop()
        # Для поворота нужны все позиции от 0 до |n| включительно.
        missing = abs(n) + 1 - len(stack)
        if missing > 0:
            stack[:0] = [0] * missing
        if n >= 0:
            stack.append(stack.pop(-1 - n))
        else:
            value = stack.pop()
            stack.insert(len(stack) + n, value)


def field_string(ip, cmd):
    count = ip.pop()
    x, y = ip.address()
    dx, dy = ip.vector()
    if cmd == "G":
        ip.push(0)
        for i in reversed(range(count)):
            ip.push(ip.space.read(x + i*dx, y + i*dy))
    else:
        for i in range(count):
            ip.space.write(x + i*dx, y + i*dy, ip.pop())


def read_string(ip):
    result = bytearray()
    while (value := ip.pop()) != 0:
        result.append(value)
    return bytes(result)


def print_number(ip, number):
    ip.stdout.write(f"{number} ".encode("ascii"))
    ip.stdout.flush()


def pop_long(ip):
    low = ip.pop() & 0xFFFFFFFF
    return (ip.pop() << 32) | low


def long_integer(ip, cmd):
    if cmd == "E":
        result = ip.pop()
    elif cmd == "Z":
        result = int(read_string(ip))
    elif cmd in "LR":
        n = ip.pop()
        value = pop_long(ip)
        result = value << min(64, n) if cmd == "L" else value >> n
    elif cmd == "P":
        print_number(ip, pop_long(ip))
        return
    elif cmd in "BN":
        value = pop_long(ip)
        result = abs(value) if cmd == "B" else -value
    else:
        b, a = pop_long(ip), pop_long(ip)
        if cmd in "DO":
            quotient = abs(a) // abs(b) if b else 0
            if (a < 0) != (b < 0):
                quotient = -quotient
            result = quotient if cmd == "D" or not b else a - quotient*b
        else:
            result = {"A": operator.add, "S": operator.sub, "M": operator.mul}[cmd](a, b)
    ip.push(result >> 32)
    ip.push(result)


def pop_float(ip):
    return struct.unpack(">f", struct.pack(">i", ip.pop()))[0]


UNARY = dict(B=math.sin, C=math.cos, E=math.asin, G=math.atan, H=math.acos,
             K=math.log, L=math.log10, N=operator.neg, Q=math.sqrt,
             T=math.tan, V=abs, X=math.exp)
BINARY = dict(A=operator.add, D=operator.truediv, M=operator.mul, S=operator.sub, Y=math.pow)


def single_float(ip, cmd):
    if cmd == "F":
        value = float(ip.pop())
    elif cmd == "R":
        value = float(read_string(ip))
    elif cmd == "I":
        ip.push(int(pop_float(ip)))
        return
    elif cmd == "P":
        print_number(ip, format(pop_float(ip), "g"))
        return
    elif cmd in UNARY:
        value = UNARY[cmd](pop_float(ip))
    else:
        b, a = pop_float(ip), pop_float(ip)
        value = BINARY[cmd](a, b)
    ip.push(struct.unpack(">i", struct.pack(">f", value))[0])


def execute(ip, cmd):
    name = ip.extensions[cmd][-1]
    if name == "ROMA":
        ip.push(ROMAN[cmd])
    elif name == "NULL":
        ip.reverse()
    elif name == "BOOL":
        if cmd == "N":
            ip.push(~ip.pop())
        else:
            operation = dict(A=operator.and_, O=operator.or_, X=operator.xor)[cmd]
            ip.push(operation(ip.pop(), ip.pop()))
    elif name == "MODU":
        b, a = ip.pop(), ip.pop()
        if not b:
            ip.push(0)
        elif cmd == "M":
            ip.push(a % b)
        elif cmd == "U":
            ip.push(a % abs(b))
        else:
            ip.push((abs(a) % abs(b)) * (-1 if a < 0 else 1))
    elif name == "REFC":
        refs = ip.machine.references
        if cmd == "R":
            refs.append(ip.vector())
            ip.push(len(refs) - 1)
        else:
            index = ip.pop()
            if 0 <= index < len(refs):
                ip.stack.extend(refs[index])
            else:
                ip.reverse()
    elif name == "HRTI":
        timer(ip, cmd)
    elif name == "FRTH":
        forth(ip, cmd)
    elif name == "JSTR":
        field_string(ip, cmd)
    else:
        try:
            if name == "LONG":
                long_integer(ip, cmd)
            else:
                single_float(ip, cmd)
        except (ValueError, ArithmeticError):
            ip.reverse()
