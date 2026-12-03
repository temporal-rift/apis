#!/usr/bin/env python3
"""Unit tests for scripts/check_spec_compat.py (stdlib unittest only).

Run from the repo root::

    python -m unittest discover -s scripts/tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check_spec_compat as gate
import spec_version


def schema(properties, required=None, **extra):
    node = {"type": "object", "properties": dict(properties)}
    if required:
        node["required"] = list(required)
    node.update(extra)
    return node


def prop(type_, **extra):
    node = {"type": type_}
    node.update(extra)
    return node


class VersionTests(unittest.TestCase):
    def test_parses_plain_semver(self):
        self.assertEqual(gate.parse_version("1.2.3"), (1, 2, 3))

    def test_rejects_snapshot_and_partial(self):
        self.assertIsNone(gate.parse_version("1.2.3-SNAPSHOT"))
        self.assertIsNone(gate.parse_version("1.2"))
        self.assertIsNone(gate.parse_version(None))

    def test_bump_classification(self):
        self.assertEqual(gate.bump_type((1, 2, 3), (1, 2, 3)), gate.NONE)
        self.assertEqual(gate.bump_type((1, 2, 3), (1, 2, 4)), gate.PATCH)
        self.assertEqual(gate.bump_type((1, 2, 3), (1, 3, 0)), gate.MINOR)
        self.assertEqual(gate.bump_type((1, 2, 3), (2, 0, 0)), gate.MAJOR)

    def test_downgrade_is_invalid(self):
        self.assertIsNone(gate.bump_type((2, 0, 0), (1, 9, 9)))
        self.assertIsNone(gate.bump_type((1, 2, 3), None))


class SpecVersionTests(unittest.TestCase):
    OPENAPI = "openapi: 3.0.3\ninfo:\n  title: T\n  version: 8.1.0\n  description: d\npaths: {}\n"

    def test_reads_info_version(self):
        self.assertEqual(spec_version.declared_version(self.OPENAPI), "8.1.0")

    def test_ignores_a_version_outside_info(self):
        text = "info:\n  title: T\ncomponents:\n  version: 9.9.9\n"
        self.assertIsNone(spec_version.declared_version(text))

    def test_accepts_quoted_versions(self):
        self.assertEqual(spec_version.declared_version("info:\n  version: '2.0.1'\n"), "2.0.1")

    def test_specs_of_a_module_must_agree(self):
        other = self.OPENAPI.replace("8.1.0", "8.2.0")
        self.assertEqual(spec_version.agreed_version({"a": self.OPENAPI, "b": self.OPENAPI}), "8.1.0")
        with self.assertRaises(ValueError):
            spec_version.agreed_version({"a": self.OPENAPI, "b": other})

    def test_a_missing_version_or_spec_is_an_error(self):
        with self.assertRaises(ValueError):
            spec_version.agreed_version({})
        with self.assertRaises(ValueError):
            spec_version.agreed_version({"a": "info:\n  title: T\n"})


class FakeLoader:
    def __init__(self, docs):
        self.docs = docs

    def load(self, path):
        return self.docs.get(path)


class SpecIntegrityTests(unittest.TestCase):
    SPEC = "m/src/main/resources/openapi/v1/m.yml"

    def errors(self, doc, extra=None):
        return gate.spec_integrity_errors(self.SPEC, FakeLoader({self.SPEC: doc, **(extra or {})}))

    def test_a_sound_spec_has_no_errors(self):
        doc = {"openapi": "3.0.3", "components": {"schemas": {"A": {"type": "string"}, "B": {"$ref": "#/components/schemas/A"}}}}
        self.assertEqual(self.errors(doc), [])

    def test_a_missing_local_ref_is_reported(self):
        doc = {"openapi": "3.0.3", "components": {"schemas": {"B": {"$ref": "#/components/schemas/Nope"}}}}
        self.assertEqual(len(self.errors(doc)), 1)
        self.assertIn("#/components/schemas/Nope", self.errors(doc)[0])

    def test_a_ref_to_an_empty_schema_is_not_missing(self):
        doc = {"openapi": "3.0.3", "components": {"schemas": {"Any": {}, "B": {"$ref": "#/components/schemas/Any"}}}}
        self.assertEqual(self.errors(doc), [])

    def test_a_missing_file_ref_is_reported(self):
        doc = {"openapi": "3.0.3", "components": {"schemas": {"B": {"$ref": "../shared/enums.yaml#/Faction"}}}}
        self.assertEqual(len(self.errors(doc)), 1)

    def test_a_shared_schema_ref_resolves_through_the_source_tree(self):
        doc = {"openapi": "3.0.3", "components": {"schemas": {"B": {"$ref": "../shared/enums.yaml#/Faction"}}}}
        shared = {"shared-schemas/enums.yaml": {"Faction": {"type": "string"}}}
        self.assertEqual(self.errors(doc, shared), [])

    def test_a_date_time_with_a_pattern_is_reported(self):
        bad = {"openapi": "3.0.3", "components": {"schemas": {"T": {"type": "string", "format": "date-time", "pattern": "^x$"}}}}
        good = {"openapi": "3.0.3", "components": {"schemas": {"T": {"type": "string", "format": "date-time"}}}}
        self.assertEqual(len(self.errors(bad)), 1)
        self.assertEqual(self.errors(good), [])

    def test_an_unparseable_or_untyped_spec_is_reported(self):
        self.assertEqual(len(self.errors(None)), 1)
        self.assertEqual(len(self.errors({"info": {}})), 1)


class SharedReferenceTests(unittest.TestCase):
    EVENT = "m-event/src/main/resources/asyncapi/asyncapi.yml"
    API = "m-api/src/main/resources/openapi/v1/m.yml"

    def referenced(self, docs, specs):
        return gate.referenced_shared_files(specs, FakeLoader(docs))

    def test_event_and_api_refs_map_to_the_source_tree(self):
        docs = {
            self.EVENT: {"components": {"schemas": {"F": {"$ref": "./shared/enums.yaml#/Faction"}}}},
            self.API: {"components": {"schemas": {"M": {"$ref": "../shared/match-points.yaml#/MatchPoints"}}}},
        }
        self.assertEqual(self.referenced(docs, [self.EVENT]), {"shared-schemas/enums.yaml"})
        self.assertEqual(self.referenced(docs, [self.API]), {"shared-schemas/match-points.yaml"})

    def test_a_shared_file_referenced_through_another_counts(self):
        docs = {
            self.API: {"components": {"schemas": {"V": {"$ref": "../shared/victory.yaml#/Victory"}}}},
            "shared-schemas/victory.yaml": {"Victory": {"properties": {"p": {"$ref": "./points.yaml#/Points"}}}},
            "shared-schemas/points.yaml": {"Points": {"type": "integer"}},
        }
        self.assertEqual(self.referenced(docs, [self.API]),
                         {"shared-schemas/victory.yaml", "shared-schemas/points.yaml"})

    def test_a_spec_without_shared_refs_references_nothing(self):
        docs = {self.API: {"components": {"schemas": {"A": {"type": "string"},
                                                      "B": {"$ref": "#/components/schemas/A"}}}}}
        self.assertEqual(self.referenced(docs, [self.API]), set())

    def test_a_missing_spec_references_nothing(self):
        self.assertEqual(self.referenced({}, [self.API]), set())

    def test_a_ref_with_dot_segments_maps_to_the_normalized_file(self):
        docs = {self.EVENT: {"components": {"schemas": {"F": {"$ref": "./shared/./enums.yaml#/Faction"}}}}}
        self.assertEqual(self.referenced(docs, [self.EVENT]), {"shared-schemas/enums.yaml"})

    def test_a_ref_leaving_the_shared_folder_is_not_a_shared_file(self):
        docs = {self.EVENT: {"components": {"schemas": {"F": {"$ref": "./shared/../other.yaml#/X"}}}}}
        self.assertEqual(self.referenced(docs, [self.EVENT]), set())


class ModuleSpecPathTests(unittest.TestCase):
    def test_only_the_module_specs_are_kept(self):
        listed = [
            "m-event/src/main/resources/asyncapi/asyncapi.yml",
            "m-api/src/main/resources/openapi/v1/m.yml",
            "m-api/src/main/resources/openapi/v1/examples/x.yml",
            "m-api/src/main/resources/application.yml",
            "m-api-extra/src/main/resources/openapi/v1/m.yml",
        ]
        self.assertEqual(gate.module_spec_paths("m-api", listed), ["m-api/src/main/resources/openapi/v1/m.yml"])
        self.assertEqual(gate.module_spec_paths("m-event", listed),
                         ["m-event/src/main/resources/asyncapi/asyncapi.yml"])


class SchemaDiffTests(unittest.TestCase):
    def compare(self, base, head):
        return gate.compare_schemas(base, head, "test", gate.NONE, [])

    def test_identical_is_none(self):
        base = schema({"a": prop("string")}, ["a"])
        self.assertEqual(self.compare(base, base), gate.NONE)

    def test_removed_property_is_breaking(self):
        base = schema({"a": prop("string"), "b": prop("string")}, ["a", "b"])
        head = schema({"a": prop("string")}, ["a"])
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_added_optional_property_is_addition(self):
        base = schema({"a": prop("string")}, ["a"])
        head = schema({"a": prop("string"), "b": prop("string")}, ["a"])
        self.assertEqual(self.compare(base, head), gate.MINOR)

    def test_added_required_property_is_breaking(self):
        base = schema({"a": prop("string")}, ["a"])
        head = schema({"a": prop("string"), "b": prop("string")}, ["a", "b"])
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_property_becomes_required_is_breaking(self):
        base = schema({"a": prop("string"), "b": prop("string")}, ["a"])
        head = schema({"a": prop("string"), "b": prop("string")}, ["a", "b"])
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_property_becomes_optional_is_compatible(self):
        base = schema({"a": prop("string"), "b": prop("string")}, ["a", "b"])
        head = schema({"a": prop("string"), "b": prop("string")}, ["a"])
        self.assertEqual(self.compare(base, head), gate.PATCH)

    def test_type_change_is_breaking(self):
        self.assertEqual(self.compare(prop("string"), prop("integer")), gate.MAJOR)

    def test_enum_removal_is_breaking(self):
        base = {"type": "string", "enum": ["A", "B"]}
        head = {"type": "string", "enum": ["A"]}
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_enum_addition_is_addition(self):
        base = {"type": "string", "enum": ["A"]}
        head = {"type": "string", "enum": ["A", "B"]}
        self.assertEqual(self.compare(base, head), gate.MINOR)

    def test_tightened_min_items_is_breaking(self):
        base = {"type": "array", "minItems": 1}
        head = {"type": "array", "minItems": 5}
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_loosened_max_items_is_compatible(self):
        base = {"type": "array", "maxItems": 3}
        head = {"type": "array", "maxItems": 7}
        self.assertEqual(self.compare(base, head), gate.PATCH)

    def test_added_unique_items_is_breaking(self):
        base = {"type": "array"}
        head = {"type": "array", "uniqueItems": True}
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_nested_property_removal_is_breaking(self):
        base = schema({"outer": schema({"x": prop("string")}, ["x"])}, ["outer"])
        head = schema({"outer": schema({}, [])}, ["outer"])
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_allof_same_branch_count_recurses_into_optional_addition(self):
        base = {"allOf": [{"$ref": "#/x"}, schema({"a": prop("string")}, ["a"])]}
        head = {"allOf": [{"$ref": "#/x"}, schema({"a": prop("string"), "b": prop("string")}, ["a"])]}
        self.assertEqual(self.compare(base, head), gate.MINOR)

    def test_allof_same_branch_count_recurses_into_required_addition(self):
        base = {"allOf": [{"$ref": "#/x"}, schema({"a": prop("string")}, ["a"])]}
        head = {"allOf": [{"$ref": "#/x"}, schema({"a": prop("string"), "b": prop("string")}, ["a", "b"])]}
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_allof_added_branch_is_breaking(self):
        base = {"allOf": [schema({"a": prop("string")}, ["a"])]}
        head = {"allOf": [schema({"a": prop("string")}, ["a"]), schema({"b": prop("string")})]}
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_allof_removed_branch_is_compatible(self):
        base = {"allOf": [schema({"a": prop("string")}, ["a"]), schema({"b": prop("string")})]}
        head = {"allOf": [schema({"a": prop("string")}, ["a"])]}
        self.assertEqual(self.compare(base, head), gate.PATCH)

    def test_oneof_same_branch_count_recurses_into_optional_addition(self):
        closed = {"additionalProperties": False}
        base = {
            "oneOf": [
                schema({"a": prop("string")}, ["a"], **closed),
                schema({"b": prop("string")}, ["b"], **closed),
            ]
        }
        head = {
            "oneOf": [
                schema({"a": prop("string"), "c": prop("string")}, ["a"], **closed),
                schema({"b": prop("string")}, ["b"], **closed),
            ]
        }
        self.assertEqual(self.compare(base, head), gate.MINOR)

    def test_oneof_change_with_open_branches_that_may_overlap_is_breaking(self):
        base = {"oneOf": [schema({"a": prop("string")}, ["a"]), schema({"b": prop("string")}, ["b"])]}
        head = {
            "oneOf": [
                schema({"a": prop("string"), "c": prop("string")}, ["a"]),
                schema({"b": prop("string")}, ["b"]),
            ]
        }
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_oneof_same_branch_count_recurses_into_required_addition(self):
        base = {"oneOf": [schema({"a": prop("string")}, ["a"]), schema({"b": prop("string")}, ["b"])]}
        head = {
            "oneOf": [
                schema({"a": prop("string"), "c": prop("string")}, ["a", "c"]),
                schema({"b": prop("string")}, ["b"]),
            ]
        }
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_oneof_new_branch_with_a_widened_shared_discriminator_is_minor(self):
        def branch(kind_values, name, extra):
            return schema(
                {"type": prop("string", enum=kind_values), name: prop(extra)},
                ["type", name],
                additionalProperties=False,
            )

        base = {"oneOf": [branch(["N", "B"], "n", "number"), branch(["N", "B"], "b", "boolean")]}
        head = {
            "oneOf": [
                branch(["N", "B", "C"], "n", "number"),
                branch(["N", "B", "C"], "b", "boolean"),
                branch(["N", "B", "C"], "c", "string"),
            ]
        }
        self.assertEqual(self.compare(base, head), gate.MINOR)

    def test_oneof_new_branch_that_may_overlap_a_kept_one_is_breaking(self):
        # {"type": "N", "n": 1, "c": "x"} matched one base branch but would match two head branches.
        def branch(kind_values, name, extra):
            return schema({"type": prop("string", enum=kind_values), name: prop(extra)}, ["type", name])

        base = {"oneOf": [branch(["N", "B"], "n", "number"), branch(["N", "B"], "b", "boolean")]}
        head = {
            "oneOf": [
                branch(["N", "B", "C"], "n", "number"),
                branch(["N", "B", "C"], "b", "boolean"),
                branch(["N", "B", "C"], "c", "string"),
            ]
        }
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_oneof_untyped_branches_are_not_disjoint_by_their_object_keywords(self):
        # The string "x" matches every branch: object keywords say nothing about non-object values.
        def untyped(name):
            return {"required": [name], "properties": {name: prop("string")}, "additionalProperties": False}

        base = {"oneOf": [untyped("a")]}
        head = {"oneOf": [untyped("a"), untyped("b")]}
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_oneof_of_different_types_gains_a_branch_as_minor(self):
        base = {"oneOf": [prop("number"), prop("boolean")]}
        head = {"oneOf": [prop("number"), prop("boolean"), prop("string")]}
        self.assertEqual(self.compare(base, head), gate.MINOR)

    def test_oneof_new_branch_overlapping_an_unchanged_one_is_breaking(self):
        base = {"oneOf": [prop("string", enum=["a"]), prop("string", enum=["b"])]}
        head = {"oneOf": [prop("string", enum=["a"]), prop("string", enum=["b"]), prop("string")]}
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_oneof_widened_kept_branches_without_a_discriminator_are_breaking(self):
        # "b" matched one base branch but two head branches, so the head rejects a value the base accepted.
        base = {"oneOf": [prop("string", enum=["a"]), prop("string", enum=["b"])]}
        head = {
            "oneOf": [
                prop("string", enum=["a", "b"]),
                prop("string", enum=["b", "c"]),
                prop("string", enum=["d"]),
            ]
        }
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_anyof_widening_finds_a_pairing_a_first_choice_would_miss(self):
        base = {"anyOf": [prop("string", enum=["A"]), prop("string", enum=["B"])]}
        head = {
            "anyOf": [
                prop("string", enum=["A", "B"]),
                prop("string", enum=["A", "C"]),
                prop("string", enum=["D"]),
            ]
        }
        self.assertEqual(self.compare(base, head), gate.MINOR)

    def test_oneof_new_branch_with_a_kept_branch_changed_incompatibly_is_breaking(self):
        base = {"oneOf": [schema({"a": prop("string")}, ["a"]), schema({"b": prop("string")}, ["b"])]}
        head = {
            "oneOf": [
                schema({"a": prop("integer")}, ["a"]),
                schema({"b": prop("string")}, ["b"]),
                schema({"c": prop("string")}, ["c"]),
            ]
        }
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_oneof_same_branch_count_with_removed_property_is_breaking(self):
        base = {"oneOf": [schema({"a": prop("string"), "c": prop("string")}, ["a"])]}
        head = {"oneOf": [schema({"a": prop("string")}, ["a"])]}
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_single_branch_allof_wrapper_is_equivalent(self):
        wrapped = {"type": "string", "enum": ["A", "B"]}
        self.assertEqual(self.compare(wrapped, {"allOf": [wrapped]}), gate.NONE)

    def test_single_branch_allof_wrapper_with_its_own_description_is_equivalent(self):
        wrapped = {"type": "object", "description": "The shared type.", "properties": {"a": prop("string")}}
        base = dict(wrapped, description="The field.")
        self.assertEqual(self.compare(base, {"allOf": [wrapped], "description": "The field."}), gate.NONE)

    def test_single_branch_allof_wrapper_records_sibling_nullable(self):
        wrapped = {"type": "string", "enum": ["A", "B"]}
        self.assertEqual(
            self.compare(wrapped, {"allOf": [wrapped], "nullable": True}),
            gate.MINOR,
        )

    def test_single_branch_allof_with_conflicting_sibling_is_not_flattened(self):
        wrapped = {"type": "string", "enum": ["A", "B"]}
        self.assertEqual(
            self.compare(wrapped, {"allOf": [wrapped], "type": "integer"}),
            gate.MAJOR,
        )

    def test_added_not_that_only_constrains_new_properties_is_addition(self):
        base = schema({"a": prop("string")}, ["a"], additionalProperties=False)
        head = schema(
            {"a": prop("string"), "b": prop("object"), "c": prop("integer")},
            ["a"],
            additionalProperties=False,
            **{"not": {
                "required": ["b"],
                "properties": {"b": {"type": "object", "minProperties": 1}},
                "not": {"required": ["c"]},
            }},
        )
        self.assertEqual(self.compare(base, head), gate.MINOR)

    def test_added_not_that_constrains_an_existing_property_is_breaking(self):
        base = schema({"a": prop("string")}, ["a"], additionalProperties=False)
        head = schema({"a": prop("string")}, ["a"], additionalProperties=False,
                      **{"not": {"required": ["a"]}})
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_added_not_is_breaking_when_base_allows_unknown_properties(self):
        base = schema({"a": prop("string")}, ["a"])
        head = schema({"a": prop("string"), "b": prop("string")}, ["a"],
                      **{"not": {"required": ["b"]}})
        self.assertEqual(self.compare(base, head), gate.MAJOR)

    def test_added_not_that_references_a_nested_existing_property_is_breaking(self):
        base = schema(
            {"a": {"type": "object", "properties": {"b": prop("string")}}},
            ["a"],
            additionalProperties=False,
        )
        head = schema(
            {"a": {"type": "object", "properties": {"b": prop("string")}}},
            ["a"],
            additionalProperties=False,
            **{"not": {"properties": {"a": {"properties": {"b": prop("string")}}}}},
        )
        self.assertEqual(self.compare(base, head), gate.MAJOR)


class DocumentDiffTests(unittest.TestCase):
    def setUp(self):
        gate.base_loader = gate.RevisionLoader(None)
        gate.head_loader = gate.RevisionLoader(None)

    def classify(self, base, head, path="openapi/v1/x.yml"):
        return gate.classify_spec_pair(path, base, head)

    def test_no_change_is_none(self):
        doc = {"openapi": "3.0.3", "paths": {}, "components": {"schemas": {}}}
        severity, _ = self.classify(doc, doc)
        self.assertEqual(severity, gate.NONE)

    def test_description_only_is_no_contract_change(self):
        base = {"openapi": "3.0.3", "info": {"title": "T", "description": "old"},
                "paths": {}}
        head = {"openapi": "3.0.3", "info": {"title": "T", "description": "new"},
                "paths": {}}
        severity, _ = self.classify(base, head)
        self.assertEqual(severity, gate.NONE)

    def test_removed_openapi_path_is_breaking(self):
        base = {"paths": {"/api/v1/a": {"get": {"operationId": "getA",
                                                "responses": {"200": {"description": "ok"}}}}},
                "components": {"schemas": {}}}
        head = {"paths": {}, "components": {"schemas": {}}}
        severity, findings = self.classify(base, head)
        self.assertEqual(severity, gate.MAJOR)
        self.assertTrue(any("removes path" in f for f in findings))

    def test_added_openapi_path_is_addition(self):
        base = {"paths": {}, "components": {"schemas": {}}}
        head = {"paths": {"/api/v1/b": {"post": {"operationId": "createB",
                                                 "responses": {"201": {"description": "ok"}}}}},
                "components": {"schemas": {}}}
        severity, _ = self.classify(base, head)
        self.assertEqual(severity, gate.MINOR)

    def test_renamed_operation_id_is_breaking(self):
        op = {"operationId": "getA", "responses": {"200": {"description": "ok"}}}
        base = {"paths": {"/api/v1/a": {"get": dict(op)}}, "components": {"schemas": {}}}
        renamed = dict(op, operationId="fetchA")
        head = {"paths": {"/api/v1/a": {"get": renamed}}, "components": {"schemas": {}}}
        severity, _ = self.classify(base, head)
        self.assertEqual(severity, gate.MAJOR)

    def test_added_required_parameter_is_breaking(self):
        base_op = {"operationId": "getA", "responses": {"200": {"description": "ok"}}}
        new_param = {"name": "filter", "in": "query", "required": True,
                     "schema": {"type": "string"}}
        head_op = dict(base_op, parameters=[new_param])
        base = {"paths": {"/a": {"get": base_op}}, "components": {"schemas": {}}}
        head = {"paths": {"/a": {"get": head_op}}, "components": {"schemas": {}}}
        severity, _ = self.classify(base, head)
        self.assertEqual(severity, gate.MAJOR)

    def test_added_optional_parameter_is_addition(self):
        base_op = {"operationId": "getA", "responses": {"200": {"description": "ok"}}}
        new_param = {"name": "filter", "in": "query", "required": False,
                     "schema": {"type": "string"}}
        head_op = dict(base_op, parameters=[new_param])
        base = {"paths": {"/a": {"get": base_op}}, "components": {"schemas": {}}}
        head = {"paths": {"/a": {"get": head_op}}, "components": {"schemas": {}}}
        severity, _ = self.classify(base, head)
        self.assertEqual(severity, gate.MINOR)

    def parameter_docs(self, base_params, head_params):
        components = {"parameters": {
            "RunId": {"name": "runId", "in": "path", "required": True, "schema": {"type": "string"}},
            "Key": {"name": "Idempotency-Key", "in": "header", "required": True,
                    "schema": {"type": "string"}}},
            "schemas": {}}
        op = {"operationId": "getA", "responses": {"200": {"description": "ok"}}}
        base = {"paths": {"/a": {"get": dict(op, parameters=base_params)}}, "components": components}
        head = {"paths": {"/a": {"get": dict(op, parameters=head_params)}}, "components": components}
        return base, head

    def test_referenced_parameters_mixed_with_inline_ones_are_compared_by_name(self):
        params = [{"$ref": "#/components/parameters/RunId"},
                  {"name": "perspective", "in": "query", "required": True, "schema": {"type": "string"}},
                  {"$ref": "#/components/parameters/Key"}]
        severity, findings = self.classify(*self.parameter_docs(params, list(params)))
        self.assertEqual(severity, gate.NONE)
        self.assertEqual(findings, [])

    def test_removing_a_referenced_parameter_is_breaking(self):
        base, head = self.parameter_docs(
            [{"$ref": "#/components/parameters/RunId"}, {"$ref": "#/components/parameters/Key"}],
            [{"$ref": "#/components/parameters/RunId"}])
        severity, findings = self.classify(base, head)
        self.assertEqual(severity, gate.MAJOR)
        self.assertTrue(any("removes parameter 'Idempotency-Key'" in f for f in findings))

    def test_adding_a_required_referenced_parameter_is_breaking(self):
        base, head = self.parameter_docs(
            [{"$ref": "#/components/parameters/RunId"}],
            [{"$ref": "#/components/parameters/RunId"}, {"$ref": "#/components/parameters/Key"}])
        severity, _ = self.classify(base, head)
        self.assertEqual(severity, gate.MAJOR)

    def test_removed_asyncapi_message_is_breaking(self):
        base = {"channels": {}, "operations": {},
                "components": {"messages": {"Known": {"name": "Known",
                                                      "payload": {"type": "object"}}},
                               "schemas": {}}}
        head = {"channels": {}, "operations": {},
                "components": {"messages": {}, "schemas": {}}}
        severity, _ = gate.classify_spec_pair("asyncapi/asyncapi.yml", base, head)
        self.assertEqual(severity, gate.MAJOR)

    def test_added_asyncapi_message_is_addition(self):
        base = {"channels": {}, "operations": {},
                "components": {"messages": {}, "schemas": {}}}
        head = {"channels": {}, "operations": {},
                "components": {"messages": {"Fresh": {"name": "Fresh",
                                                      "payload": {"type": "object"}}},
                               "schemas": {}}}
        severity, _ = gate.classify_spec_pair("asyncapi/asyncapi.yml", base, head)
        self.assertEqual(severity, gate.MINOR)

    def test_removed_payload_field_is_breaking(self):
        base_msg = {"name": "E", "payload": schema(
            {"gameId": prop("string")}, ["gameId"])}
        head_msg = {"name": "E", "payload": schema({}, [])}
        base = {"channels": {}, "operations": {},
                "components": {"messages": {"E": base_msg}, "schemas": {}}}
        head = {"channels": {}, "operations": {},
                "components": {"messages": {"E": head_msg}, "schemas": {}}}
        severity, _ = gate.classify_spec_pair("asyncapi/asyncapi.yml", base, head)
        self.assertEqual(severity, gate.MAJOR)

    def test_new_spec_file_is_addition(self):
        severity, _ = self.classify(None, {"paths": {}})
        self.assertEqual(severity, gate.MINOR)

    def test_removed_spec_file_is_breaking(self):
        severity, _ = self.classify({"paths": {}}, None)
        self.assertEqual(severity, gate.MAJOR)

    def test_shared_enum_removal_is_breaking(self):
        base = {"Faction": {"type": "string", "enum": ["A", "B"]}}
        head = {"Faction": {"type": "string", "enum": ["A"]}}
        severity, _ = gate.classify_shared_pair("shared-schemas/enums.yaml", base, head)
        self.assertEqual(severity, gate.MAJOR)

    def test_shared_enum_addition_is_addition(self):
        base = {"Faction": {"type": "string", "enum": ["A"]}}
        head = {"Faction": {"type": "string", "enum": ["A", "B"]}}
        severity, _ = gate.classify_shared_pair("shared-schemas/enums.yaml", base, head)
        self.assertEqual(severity, gate.MINOR)


class VerdictTests(unittest.TestCase):
    def test_required_bump_mapping(self):
        self.assertIsNone(gate.required_bump(gate.NONE))
        self.assertIsNone(gate.required_bump(gate.PATCH))
        self.assertEqual(gate.required_bump(gate.MINOR), "minor")
        self.assertEqual(gate.required_bump(gate.MAJOR), "major")


if __name__ == "__main__":
    unittest.main()
