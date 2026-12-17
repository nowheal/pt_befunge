"""Поле Befunge-98. В памяти хранятся только непустые клетки."""

from .interpreter import BefungeError


class Space:
    def __init__(self, source):
        rows = source.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "").split("\n")
        self.cells = {(x, y): ord(c) for y, row in enumerate(rows)
                      for x, c in enumerate(row) if c != " "}
        self._bounds = None

    def read(self, x, y):
        return self.cells.get((x, y), 32)

    def write(self, x, y, value):
        if value == 32:
            self.cells.pop((x, y), None)
        else:
            self.cells[x, y] = value
        self._bounds = None

    def bounds(self):
        if not self.cells:
            raise BefungeError("На поле нет команд.")
        if self._bounds is None:
            xs, ys = zip(*self.cells)
            self._bounds = (min(xs), min(ys), max(xs), max(ys))
        return self._bounds

    def move(self, x, y, direction, steps):
        """При переходе за границу остаёмся на прямой движения."""
        dx, dy = direction
        if not dx and not dy:
            return x, y
        left, top, right, bottom = self.bounds()
        # Найдём диапазон целых шагов, при которых обе координаты внутри поля.
        limits = []
        for pos, delta, low, high in ((x, dx, left, right), (y, dy, top, bottom)):
            if delta < 0:
                low, high = high, low
            if delta:
                limits.append((-((pos - low) // delta), (high - pos) // delta))
        first = max(a for a, b in limits)
        last = min(b for a, b in limits)
        if last < first:
            raise BefungeError("На линии движения нет клеток поля.")
        # После удаления крайней клетки указатель может оказаться вне поля.
        if last < 0 and steps > 0:
            steps += last
        elif first > 0 and steps < 0:
            steps += first
        n = first + (steps - first) % (last - first + 1)
        return x + dx * n, y + dy * n

    def next_cell(self, x, y, direction, marker=None):
        """Ищем непустую клетку или конец комментария даже через большой пробел."""
        dx, dy = direction
        if not (dx or dy):
            raise BefungeError("Указатель не может выйти из пустой клетки.")
        # На коротких промежутках проще проверить соседние клетки.
        # Для больших расстояний ищем по заполненным клеткам, как и при переносе.
        for n in range(1, 17):
            cx, cy = x + dx * n, y + dy * n
            value = self.cells.get((cx, cy))
            if value is not None and (marker is None or value == marker):
                return cx, cy
        best = None
        for (cx, cy), value in self.cells.items():
            if marker is not None and value != marker:
                continue
            n = (cx - x) // dx if dx else (cy - y) // dy
            if (x + dx*n, y + dy*n) != (cx, cy):
                continue
            order = (n <= 0, n)
            if best is None or order < best[0]:
                best = order, cx, cy
        if best is None:
            raise BefungeError("На линии движения нет доступных команд.")
        return best[1], best[2]
