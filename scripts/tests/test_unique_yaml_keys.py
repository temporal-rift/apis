"""Contract generators must never have to choose between duplicate YAML keys."""

import unittest
from pathlib import Path

import yaml


class ContractLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        seen = set()
        for key, _ in node.value:
            if key.value in seen:
                raise ValueError(f"Duplicate key {key.value!r} at line {key.start_mark.line + 1}")
            seen.add(key.value)
        return super().construct_mapping(node, deep=deep)


class UniqueContractKeys(unittest.TestCase):
    def test_contract_sources(self):
        root = Path(__file__).resolve().parents[2]
        modules = list(root.glob("*/src/main/resources/**/*.y*ml"))
        shared = list((root / "shared-schemas").rglob("*.y*ml"))
        self.assertTrue(modules)
        self.assertTrue(shared)
        for path in modules + shared:
            with self.subTest(spec=str(path.relative_to(root))):
                yaml.load(path.read_text(encoding="utf-8"), Loader=ContractLoader)

    def test_empty_value_cannot_hide_a_duplicate(self):
        with self.assertRaisesRegex(ValueError, "Duplicate key 'description' at line 3"):
            yaml.load("schema:\n  description: >-\n  description: text\n", Loader=ContractLoader)
