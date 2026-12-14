import unittest

from drift.ingest import default_block
from drift.literals import literal


class StaticLiterals(unittest.TestCase):
    def test_preserve_nested_container_and_scalar_types(self):
        value = literal('{"cfg": (True, 1, 1.0, None, ["x", -3])}')
        self.assertEqual(value["type"], "dict")
        sequence = value["value"]["cfg"]
        self.assertEqual(sequence["type"], "tuple")
        self.assertEqual([v["type"] for v in sequence["value"]], ["bool", "int", "float", "none", "list"])
        self.assertEqual(sequence["value"][-1]["value"][-1], {"type": "int", "value": -3})

    def test_reject_expressions_and_unrepresentable_values(self):
        for value in ('{"x": execute()}', 'dict(a=1)', '{**x}', '{"x":1,"x":2}', '{1:"x"}',
                      '[y for y in []]', '1 + 2', '1e999', '"x" * 5000',
                      '[' * 15 + '1' + ']' * 15, repr('x' * 4100)):
            with self.subTest(value=value[:60]):
                self.assertIsNone(literal(value))

    def test_block_preserves_source_range_and_stops_at_prose(self):
        lines = ["Default::", "", "    {", '        "default": ["first", None],',
                 "", "    }", "", "The discussion starts here."]
        value, end = default_block(lines, 0, len(lines))
        self.assertEqual(value["value"]["default"]["value"][1], {"type": "none", "value": None})
        self.assertEqual((end, lines[end - 1]), (6, "    }"))
