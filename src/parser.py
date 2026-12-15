"""Синтаксический разбор учебного языка с помощью Lark."""

from pathlib import Path

from lark import Lark, UnexpectedInput


class ConfigError(ValueError):
    """Ошибка входной конфигурации."""


GRAMMAR = Path(__file__).with_name("grammar.lark")
PARSER = Lark.open(str(GRAMMAR), parser="earley", propagate_positions=True,
                   maybe_placeholders=False)


def parse(text):
    """Построить дерево разбора или сообщить позицию ошибки."""
    try:
        return PARSER.parse(text)
    except UnexpectedInput as error:
        context = error.get_context(text).rstrip()
        raise ConfigError(
            f"Синтаксическая ошибка: строка {error.line}, "
            f"столбец {error.column}.\n{context}"
        ) from error
