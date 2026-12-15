"""Командная строка транслятора и запись YAML."""

import argparse
from pathlib import Path
import sys

import yaml

from src.evaluator import evaluate
from src.parser import ConfigError


def build_parser():
    """Описать обязательные пути к входному и выходному файлам."""
    parser = argparse.ArgumentParser(description="Транслятор в YAML, вариант 9")
    parser.add_argument("-i", "--input", required=True, type=Path,
                        help="Входной файл учебного языка")
    parser.add_argument("-o", "--output", required=True, type=Path,
                        help="Выходной YAML-файл")
    return parser


def translate(input_path, output_path):
    """Прочитать конфигурацию, вычислить значения и записать YAML."""
    if input_path.resolve() == output_path.resolve():
        raise ConfigError("Входной и выходной файлы должны различаться")
    data = evaluate(input_path.read_text(encoding="utf-8"))
    text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    output_path.write_text(text, encoding="utf-8")


def main(argv=None):
    """Выполнить трансляцию; при ошибке вернуть ненулевой код."""
    args = build_parser().parse_args(argv)
    try:
        translate(args.input, args.output)
    except (ConfigError, OSError, UnicodeError, RecursionError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
