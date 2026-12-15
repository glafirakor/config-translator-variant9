"""Проверки синтаксиса, вычислений, вложенности и командной строки."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml

from src.evaluator import evaluate
from src.parser import ConfigError


ROOT = Path(__file__).resolve().parents[1]


class SyntaxTests(unittest.TestCase):
    """Проверки конструкций учебного языка."""

    def test_numbers(self):
        """Положительные числа, включая многозначные."""
        self.assertEqual(evaluate("12345"), 12345)

    def test_comments(self):
        """Оба вида комментариев внутри и вне словаря."""
        text = "// heading\n table([A=1, {{!--\n #{}\n--}} b=2 // x\n])"
        self.assertEqual(evaluate(text), {"A": 1, "b": 2})

    def test_nested_tables(self):
        """Словари произвольной вложенности и пустой словарь."""
        text = "table([A=table([B=table([c=7])]), Empty=table([])])"
        self.assertEqual(evaluate(text), {"A": {"B": {"c": 7}}, "Empty": {}})

    def test_names_and_trailing_comma(self):
        """Латинские имена обоих регистров и завершающая запятая."""
        self.assertEqual(evaluate("table([Ab=1,])"), {"Ab": 1})

    def test_invalid_syntax(self):
        """Запрет недопустимых литералов и конструкций."""
        cases = ["0", "01", "-1", "1.5", "table([x1=2])",
                 "table([a_b=1])", "table([я=1])", "table([a=1 b=2])",
                 "table([a=1]", "{{!-- open", "#{+ 1}", "#{+ 1 2 3}",
                 "table([a='text'])", "[1,2]", "1 2", "", "#{mod 2 1}",
                 "a := 1", "table([a=1]);"]
        for text in cases:
            with self.subTest(text=text):
                with self.assertRaisesRegex(ConfigError, "Синтаксическая"):
                    evaluate(text)

    def test_error_position(self):
        """Диагностика содержит строку и столбец."""
        with self.assertRaisesRegex(ConfigError, "строка 2, столбец"):
            evaluate("// comment\n table([a=0])")


class EvaluationTests(unittest.TestCase):
    """Проверки констант и префиксной арифметики."""

    def test_operations(self):
        """Все пять операций, включая дробный и отрицательный результат."""
        cases = {"#{+ 3 2}": 5, "#{- 2 3}": -1, "#{* 3 4}": 12,
                 "#{/ 3 2}": 1.5, "#{pow 2 3}": 8, "#{- 2 2}": 0}
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(evaluate(text), expected)

    def test_constants(self):
        """Объявление числа, выражения и словаря; повторное использование."""
        text = "a := 4 b := #{+ a 2} c := table([x=#{b}]) #{c}"
        self.assertEqual(evaluate(text), {"x": 6})

    def test_nested_expressions(self):
        """Вложенные операции в обоих допустимых вариантах записи."""
        self.assertEqual(evaluate("#{+ 2 * 3 4}"), 14)
        self.assertEqual(evaluate("#{+ 2 #{* 3 4}}"), 14)

    def test_semantic_errors(self):
        """Неизвестные имена, дубликаты, типы и деление на ноль."""
        cases = ["#{missing}", "a := #{b} b := 2 #{a}",
                 "a := 1 a := 2 #{a}", "table([x=1,x=2])",
                 "#{/ 1 #{- 2 2}}", "a := table([]) #{+ a 1}"]
        for text in cases:
            with self.subTest(text=text):
                with self.assertRaises(ConfigError):
                    evaluate(text)

    def test_keyword_names(self):
        """Имена из букв разрешены даже при совпадении с операцией."""
        text = "table := 2 pow := 3 table([x=#{+ table pow}])"
        self.assertEqual(evaluate(text), {"x": 5})

    def test_independent_documents(self):
        """Константы не переносятся между документами."""
        self.assertEqual(evaluate("a := 1 #{a}"), 1)
        with self.assertRaises(ConfigError):
            evaluate("#{a}")


class CliTests(unittest.TestCase):
    """Проверки файлового ввода-вывода и кодов завершения."""

    def invoke(self, source, target):
        """Запустить CLI отдельным процессом."""
        command = [sys.executable, "-m", "src.main", "--input", str(source),
                   "--output", str(target)]
        return subprocess.run(command, cwd=ROOT, capture_output=True,
                              text=True, check=False)

    def test_examples(self):
        """Оба предметных примера дают ожидаемый YAML."""
        expected = {
            "server": {"server": {"port": 8080, "workers": 4,
                                  "connections": 1000,
                                  "limits": {"memory": 512, "timeout": 30}}},
            "greenhouse": {"irrigation": {"period": 20.0, "duration": 15},
                           "sensors": {"count": 32, "poll": 10}},
        }
        with tempfile.TemporaryDirectory() as folder:
            for name, value in expected.items():
                with self.subTest(name=name):
                    source = ROOT / "examples" / f"{name}.conf"
                    target = Path(folder) / f"{name}.yaml"
                    result = self.invoke(source, target)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(yaml.safe_load(target.read_text()), value)

    def test_invalid_input_preserves_output(self):
        """Ошибка не перезаписывает существующий выходной файл."""
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "bad.conf"
            target = Path(folder) / "result.yaml"
            source.write_text("table([x=0])", encoding="utf-8")
            target.write_text("old", encoding="utf-8")
            result = self.invoke(source, target)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Синтаксическая ошибка", result.stderr)
            self.assertEqual(target.read_text(), "old")

    def test_missing_input(self):
        """Отсутствующий входной файл дает сообщение об ошибке."""
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "missing.conf"
            target = Path(folder) / "result.yaml"
            result = self.invoke(source, target)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Ошибка", result.stderr)
            self.assertFalse(target.exists())

    def test_same_file(self):
        """Запрещена перезапись входной конфигурации."""
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.conf"
            source.write_text("1", encoding="utf-8")
            result = self.invoke(source, source)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(source.read_text(), "1")


if __name__ == "__main__":
    unittest.main()
