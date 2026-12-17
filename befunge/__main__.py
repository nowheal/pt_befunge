import argparse
import os
import sys
from pathlib import Path

from .debugger import debug
from .funge98 import Funge98
from .interpreter import BefungeError, Interpreter


def main() -> int:
    parser = argparse.ArgumentParser(description="Запускает программу на Befunge-93 или Befunge-98.")
    parser.add_argument("file", type=Path, help="путь к файлу программы")
    parser.add_argument("--debug", action="store_true", help="пошаговая отладка")
    parser.add_argument("--funge98", action="store_true", help="включить Befunge-98")
    args = parser.parse_args()
    try:
        data = args.file.read_bytes()
        streams = sys.stdin.buffer, sys.stdout.buffer, sys.stderr
        if args.funge98:
            vm = Funge98(data.decode("latin-1"), *streams, filename=str(args.file))
        else:
            vm = Interpreter(data.decode("ascii"), *streams)
        if args.debug:
            debug(vm)
        else:
            vm.run()
    except UnicodeDecodeError:
        print("Ошибка: исходный файл должен содержать только ASCII.", file=sys.stderr)
        return 1
    except BrokenPipeError:
        # При завершении Python ещё раз сбрасывает буфер stdout.
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        print("Ошибка: канал вывода закрыт.", file=sys.stderr)
        return 1
    except (OSError, BefungeError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Выполнение прервано.", file=sys.stderr)
        return 130
    return vm.exit_code if args.funge98 else 0


if __name__ == "__main__":
    sys.exit(main())
