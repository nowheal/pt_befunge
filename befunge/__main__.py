import argparse
import sys
from pathlib import Path

from .interpreter import BefungeError, Interpreter


def main() -> int:
    parser = argparse.ArgumentParser(description="Запускает программу на Befunge-93.")
    parser.add_argument("file", type=Path, help="путь к файлу программы")
    args = parser.parse_args()
    try:
        source = args.file.read_bytes().decode("ascii")
        Interpreter(source, sys.stdin.buffer, sys.stdout.buffer, sys.stderr).run()
    except UnicodeDecodeError:
        print("Ошибка: исходный файл должен содержать только ASCII.", file=sys.stderr)
        return 1
    except (OSError, BefungeError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Выполнение прервано.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
