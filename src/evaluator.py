"""Вычисление констант и преобразование дерева разбора в данные."""

import math
import operator

from lark import Transformer
from lark.exceptions import VisitError

from src.parser import ConfigError, parse


OPERATIONS = {
    "add": operator.add,
    "subtract": operator.sub,
    "multiply": operator.mul,
    "divide": operator.truediv,
    "power": operator.pow,
}


class Evaluator(Transformer):
    """Вычислить узлы дерева снизу вверх в порядке объявления."""

    def __init__(self):
        """Создать отдельную таблицу констант для каждого документа."""
        super().__init__()
        self.constants = {}

    def start(self, children):
        """Вернуть корневое значение без служебных объявлений."""
        return children[-1]

    def number(self, children):
        """Преобразовать положительный целочисленный литерал."""
        return int(children[0])

    def declaration(self, children):
        """Сохранить вычисленную константу и запретить переобъявление."""
        name, value = children
        if name in self.constants:
            raise ConfigError(f"Повторное объявление константы: {name}")
        self.constants[name] = value

    def reference(self, children):
        """Получить значение ранее объявленной константы."""
        name = children[0]
        if name not in self.constants:
            raise ConfigError(f"Неизвестная константа: {name}")
        return self.constants[name]

    def pair(self, children):
        """Преобразовать пару словаря в ключ и значение."""
        name, value = children
        return str(name), value

    def table(self, children):
        """Собрать словарь, проверяя уникальность ключей."""
        result = {}
        for name, value in children:
            if name in result:
                raise ConfigError(f"Повторный ключ словаря: {name}")
            result[name] = value
        return result

    def binary(self, children):
        """Вычислить бинарное префиксное выражение."""
        operation, left, right = children
        return calculate(operation.data, left, right)


def calculate(operation, left, right):
    """Применить арифметическую операцию только к числам."""
    if not all(isinstance(value, (int, float)) for value in (left, right)):
        raise ConfigError("Арифметические операнды должны быть числами")
    try:
        result = OPERATIONS[operation](left, right)
    except (ArithmeticError, ValueError) as error:
        raise ConfigError(f"Ошибка вычисления: {error}") from error
    if isinstance(result, complex):
        raise ConfigError("Комплексный результат не поддерживается")
    if isinstance(result, float) and not math.isfinite(result):
        raise ConfigError("Неконечный результат вычисления")
    return result


def evaluate(text):
    """Разобрать документ и вычислить все константные выражения."""
    try:
        return Evaluator().transform(parse(text))
    except VisitError as error:
        raise ConfigError(str(error.orig_exc)) from error
