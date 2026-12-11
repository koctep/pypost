"""Characterization tests for ``LibraryVariableResolver.resolve`` (PYPOST-1718, FR-8).

These tests pin the behaviour of the resolver at ``024814c4`` before its per-layer helper
split. They PASS on the original code and must keep passing, unchanged, after Step 4:
write order and provenance key order, the collection filter rule, the short-name double
write, profile selection, manifest fallback schemas, validation and redaction, strict-mode
codes and precedence, the three log records, and ``resolve_context`` equivalence.
Case IDs CH-1..CH-15 follow ``ai-tasks/PYPOST-1718/20-architecture.md`` § Test plan.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any, Optional

import pytest

from pypost.core.variable_resolver import LibraryVariableResolver
from pypost.models.collection_variable import CollectionVariable
from pypost.models.library_manifest import (
    LibraryManifest,
    LocalLibraryOverlay,
    ManifestDiagnosticError,
    VariableProvenance,
    VariableResolutionContext,
    VariableResolutionResult,
)
from pypost.models.models import Collection

pytestmark = pytest.mark.timeout(30)

LOGGER_NAME = "pypost.core.variable_resolver"
DEFAULT = VariableProvenance.DEFAULT
PROFILE = VariableProvenance.PROFILE
OVERRIDE = VariableProvenance.LOCAL_OVERRIDE
SECRET = VariableProvenance.LOCAL_SECRET


def _var(
    name: str,
    type_: str = "string",
    default: Any = None,
    required: bool = False,
    secret: bool = False,
) -> CollectionVariable:
    """Build a collection variable schema."""
    return CollectionVariable(
        name=name, type=type_, default=default, required=required, secret=secret
    )


def _manifest(
    variables: Optional[list[CollectionVariable]] = None,
    presets: Optional[dict[str, dict[str, Any]]] = None,
    collections: Optional[list[str]] = None,
) -> LibraryManifest:
    """Build a manifest; collections default to the ``svc`` collection only."""
    return LibraryManifest(
        id="lib-1",
        name="Lib",
        collections=collections or ["collections/svc.json"],
        variables=variables or [],
        presets=presets or {},
    )


def _collection(
    variables: Optional[list[CollectionVariable]] = None,
    presets: Optional[dict[str, dict[str, Any]]] = None,
    name: str = "Svc",
    col_id: str = "col-svc",
) -> Collection:
    """Build the current collection (name ``Svc``, id ``col-svc`` by default)."""
    return Collection(id=col_id, name=name, variables=variables or [], presets=presets or {})


def _overlay(
    overrides: Optional[dict[str, Any]] = None,
    secrets: Optional[dict[str, Any]] = None,
    active_profile: Optional[str] = None,
) -> LocalLibraryOverlay:
    """Build a local overlay for library ``lib-1``."""
    return LocalLibraryOverlay(
        library_id="lib-1",
        active_profile=active_profile,
        overrides=overrides or {},
        secrets=secrets or {},
    )


def _resolve(**kwargs: Any) -> VariableResolutionResult:
    """Resolve with a fresh LibraryVariableResolver."""
    return LibraryVariableResolver().resolve(**kwargs)


# --- CH-1: layer precedence (FR-4) --------------------------------------------------------

LAYERS = ["manifest_default", "collection_default", "manifest_preset", "collection_preset",
          "override", "secret"]


@pytest.mark.parametrize(
    ("top", "value", "prov"),
    [
        (0, "m-def", DEFAULT),
        (1, "c-def", DEFAULT),
        (2, "m-pre", PROFILE),
        (3, "c-pre", PROFILE),
        (4, "ovr", OVERRIDE),
        (5, "sec", SECRET),
    ],
    ids=LAYERS,
)
def test_ch1_layer_precedence(top: int, value: str, prov: VariableProvenance) -> None:
    on = set(LAYERS[: top + 1])
    manifest = _manifest(
        variables=[_var("k", default="m-def")],
        presets={"dev": {"k": "m-pre"}} if "manifest_preset" in on else {},
    )
    collection = _collection(
        variables=[_var("k", default="c-def" if "collection_default" in on else None)],
        presets={"dev": {"k": "c-pre"}} if "collection_preset" in on else {},
    )
    overlay = _overlay(
        overrides={"k": "ovr"} if "override" in on else {},
        secrets={"k": "sec"} if "secret" in on else {},
    )

    result = _resolve(
        manifest=manifest, overlay=overlay, active_profile="dev", collection=collection
    )

    assert result.variables == {"k": value}
    assert result.provenance == {"k": prov}
    assert result.errors == []


# --- CH-2 / CH-3: insertion order (FR-4, NFR-1) -------------------------------------------


def test_ch2_write_order_and_provenance_key_order() -> None:
    manifest = _manifest(
        variables=[_var("mdef", default="md")],
        presets={"dev": {"svc.p1": "1", "p0": "0"}},
    )
    collection = _collection(
        variables=[_var("base", default="b")],
        presets={"dev": {"svc.p2": "2", "mdef": "mp"}},
    )
    overlay = _overlay(
        overrides={"Svc.o1": "x", "o0": "y"},
        secrets={"col-svc.s1": "s", "base": "bs"},
    )

    result = _resolve(
        manifest=manifest, overlay=overlay, active_profile="dev", collection=collection
    )

    expected_order = [
        "mdef", "base", "p0", "svc.p1", "p1", "svc.p2", "p2", "o0", "Svc.o1", "o1",
        "col-svc.s1", "s1",
    ]
    assert list(result.variables) == expected_order
    assert list(result.provenance) == expected_order
    assert result.variables == {
        "mdef": "mp", "base": "bs", "p0": "0", "svc.p1": "1", "p1": "1", "svc.p2": "2",
        "p2": "2", "o0": "y", "Svc.o1": "x", "o1": "x", "col-svc.s1": "s", "s1": "s",
    }
    assert result.provenance == {
        "mdef": PROFILE, "base": SECRET, "p0": PROFILE, "svc.p1": PROFILE, "p1": PROFILE,
        "svc.p2": PROFILE, "p2": PROFILE, "o0": OVERRIDE, "Svc.o1": OVERRIDE, "o1": OVERRIDE,
        "col-svc.s1": SECRET, "s1": SECRET,
    }


def test_ch3_dotted_keys_last_stable_short_name_follows_full_key() -> None:
    manifest = _manifest(presets={"dev": {"col.a": 1, "b": 2, "col.c": 3}})
    collection = _collection(name="Col", col_id="x1")

    result = _resolve(manifest=manifest, active_profile="dev", collection=collection)

    assert list(result.variables) == ["b", "col.a", "a", "col.c", "c"]
    assert result.variables == {"b": 2, "col.a": 1, "a": 1, "col.c": 3, "c": 3}
    assert set(result.provenance.values()) == {PROFILE}


# --- CH-4 .. CH-9: collection filter rule (FR-4, FR-5) ------------------------------------


@pytest.mark.parametrize(
    ("col_id", "key"),
    [
        ("col-abc", "My Coll.x"),
        ("col-abc", "my coll.x"),
        ("col-abc", "my_coll.x"),
        ("col-abc", "my-coll.x"),
        ("col-abc", "col-abc.x"),
        ("col-abc", "abc.x"),
        ("col_abc", "col_abc.x"),
        ("col_abc", "abc.x"),
        ("col-abc", "coll.x"),  # own manifest stem "coll" (substring of the name)
        ("col-abc", "l_ab.x"),  # own manifest stem "l-ab" (in the id), "_" variant
    ],
)
def test_ch4_own_prefix_matrix_writes_full_key_and_short_name(col_id: str, key: str) -> None:
    manifest = _manifest(collections=["collections/coll.json", "collections/l-ab.json"])
    collection = _collection(name="My Coll", col_id=col_id)

    result = _resolve(
        manifest=manifest, overlay=_overlay(overrides={key: "v"}), collection=collection
    )

    assert result.variables == {key: "v", "x": "v"}
    assert result.provenance == {key: OVERRIDE, "x": OVERRIDE}


def test_ch5_other_prefix_dropped_unless_collection_variable_name() -> None:
    overlay = _overlay(overrides={"other.x": "v", "svc.y": "w", "svc.": "z"})

    dropped = _resolve(overlay=overlay, collection=_collection())
    kept = _resolve(overlay=overlay, collection=_collection(variables=[_var("other.x")]))

    assert dropped.variables == {"svc.y": "w", "y": "w", "svc.": "z"}
    assert kept.variables == {"other.x": "v", "svc.y": "w", "y": "w", "svc.": "z"}
    assert kept.provenance == {
        "other.x": OVERRIDE,
        "svc.y": OVERRIDE,
        "y": OVERRIDE,
        "svc.": OVERRIDE,
    }


def test_ch6_other_manifest_stem_filters_layers_schemas_and_defaults() -> None:
    manifest = _manifest(
        collections=["collections/svc.json", "collections/other_svc.json"],
        variables=[
            _var("other_svc", default="a"),
            _var("other_svc_token", required=True),
            _var("other-svc-token", default=5, type_="integer"),
            _var("other_svcx", default="keep", required=True),
        ],
    )
    overlay = _overlay(
        overrides={
            "other_svc": "o1", "other_svc_token": "o2", "other-svc-token": "o3",
            "other_svcx": "o4",
        }
    )

    result = _resolve(manifest=manifest, overlay=overlay, collection=_collection())

    assert result.variables == {"other_svcx": "o4"}
    assert result.provenance == {"other_svcx": OVERRIDE}
    assert result.missing_required == []
    assert result.errors == []


def test_ch7_no_collection_filters_nothing() -> None:
    manifest = _manifest(
        collections=["collections/other_svc.json"],
        variables=[_var("other_svc", default="d")],
    )
    overlay = _overlay(overrides={"any.x": 1, "other_svc_token": "t"})

    result = _resolve(manifest=manifest, overlay=overlay)

    assert list(result.variables) == ["other_svc", "other_svc_token", "any.x"]
    assert result.variables == {"other_svc": "d", "other_svc_token": "t", "any.x": 1}
    assert result.provenance == {
        "other_svc": DEFAULT, "other_svc_token": OVERRIDE, "any.x": OVERRIDE,
    }


def test_ch8_collection_schema_authoritative_manifest_fallback() -> None:
    manifest = _manifest(variables=[_var("port", type_="string", default="8080")])

    authoritative = _resolve(
        manifest=manifest, collection=_collection(variables=[_var("port", type_="integer")])
    )
    fallback = _resolve(manifest=manifest, collection=_collection(variables=[]))

    assert authoritative.variables == {"port": "8080"}
    assert authoritative.provenance == {"port": DEFAULT}
    assert authoritative.errors == [
        "Variable 'port' value '8080' is not of expected type 'integer'"
    ]
    assert fallback.variables == {"port": "8080"}
    assert fallback.errors == []


def test_ch9_duck_typed_collection_without_variables_or_presets() -> None:
    named: Any = SimpleNamespace(name="Svc", id="col-svc")
    id_only: Any = SimpleNamespace(id="col-abc")
    manifest = _manifest(presets={"dev": {"svc.y": 2}})

    by_name = _resolve(
        manifest=manifest,
        overlay=_overlay(overrides={"svc.x": 1}),
        active_profile="dev",
        collection=named,
    )
    by_id = _resolve(overlay=_overlay(overrides={"abc.x": 1, "other.z": 2}), collection=id_only)

    assert list(by_name.variables) == ["svc.y", "y", "svc.x", "x"]
    assert by_name.variables == {"svc.y": 2, "y": 2, "svc.x": 1, "x": 1}
    assert by_id.variables == {"abc.x": 1, "x": 1}


# --- CH-10: profile selection (FR-4) ------------------------------------------------------


@pytest.mark.parametrize(
    ("active_profile", "overlay_profile", "value", "prov"),
    [
        ("dev", "prod", "dev", PROFILE),
        (None, "prod", "prod", PROFILE),
        ("", "prod", "base", DEFAULT),
        ("missing", "prod", "base", DEFAULT),
    ],
    ids=["argument-wins", "overlay-fallback", "empty-argument", "unknown-profile"],
)
def test_ch10_profile_argument_vs_overlay(
    active_profile: Optional[str], overlay_profile: str, value: str, prov: VariableProvenance
) -> None:
    manifest = _manifest(
        variables=[_var("k", default="base")],
        presets={"dev": {"k": "dev"}, "prod": {"k": "prod"}},
    )

    result = _resolve(
        manifest=manifest,
        overlay=_overlay(active_profile=overlay_profile),
        active_profile=active_profile,
    )

    assert result.variables == {"k": value}
    assert result.provenance == {"k": prov}


def test_ch10_no_overlay_and_non_dict_collection_preset() -> None:
    manifest = _manifest(variables=[_var("k", default="base")], presets={"dev": {"k": "dev"}})
    duck: Any = SimpleNamespace(
        name="Svc", id="col-svc", variables=[], presets={"dev": ["not", "a", "dict"]}
    )

    no_profile = _resolve(manifest=manifest)
    non_dict = _resolve(manifest=manifest, active_profile="dev", collection=duck)

    assert no_profile.variables == {"k": "base"}
    assert no_profile.provenance == {"k": DEFAULT}
    assert non_dict.variables == {"k": "dev"}
    assert non_dict.provenance == {"k": PROFILE}


# --- CH-11 / CH-12: validation, redaction, required (FR-6, NFR-5) -------------------------


def test_ch11_type_errors_redact_secret_schemas_and_skip_none() -> None:
    collection = _collection(
        variables=[
            _var("count", type_="integer"),
            _var("token", secret=True),
            _var("api_key", secret=True),
            _var("opt", type_="integer"),
        ]
    )
    overlay = _overlay(
        overrides={"count": "abc", "token": 123456, "opt": None},
        secrets={"api_key": 987654},
    )

    result = _resolve(overlay=overlay, collection=collection)

    assert result.errors == [
        "Variable 'count' value 'abc' is not of expected type 'integer'",
        "Variable 'token' value [REDACTED] is not of expected type 'string'",
        "Variable 'api_key' value [REDACTED] is not of expected type 'string'",
    ]
    joined = " ".join(result.errors)
    assert "123456" not in joined and "987654" not in joined
    assert result.variables["opt"] is None


def test_ch12_missing_required_in_schema_order() -> None:
    manifest = _manifest(variables=[_var("m", required=True)])
    collection = _collection(
        variables=[
            _var("a", required=True),
            _var("b", required=True),
            _var("c", required=True),
            _var("d"),
        ]
    )

    result = _resolve(
        manifest=manifest, overlay=_overlay(overrides={"b": "", "c": "ok"}), collection=collection
    )

    assert result.missing_required == ["m", "a", "b"]
    assert result.is_valid is False


# --- CH-13: strict mode codes and precedence (FR-6) ---------------------------------------

STRICT_COLLECTION_VARS = [
    _var("a", required=True),
    _var("b", required=True),
    _var("n", type_="integer"),
    _var("q", type_="integer"),
]
TYPE_ERRORS = [
    "Variable 'n' value 'x' is not of expected type 'integer'",
    "Variable 'q' value 'y' is not of expected type 'integer'",
]


def _strict_overlay(missing: bool, wrong: bool) -> LocalLibraryOverlay:
    """Overlay that leaves required ``a`` / ``b`` unset and / or mistypes ``n`` / ``q``."""
    overrides: dict[str, Any] = {} if missing else {"a": "1", "b": "2"}
    overrides.update({"n": "x", "q": "y"} if wrong else {"n": 1, "q": 2})
    return _overlay(overrides=overrides)


@pytest.mark.parametrize(
    ("missing", "wrong", "code", "message", "details"),
    [
        (
            True, False, "MISSING_REQUIRED_SECRET",
            "Missing required variables or secrets: a, b",
            {"missing_required": ["a", "b"]},
        ),
        (
            False, True, "TYPE_MISMATCH",
            "Variable validation failed: " + "; ".join(TYPE_ERRORS),
            {"errors": TYPE_ERRORS},
        ),
        (
            True, True, "MISSING_REQUIRED_SECRET",
            "Missing required variables or secrets: a, b",
            {"missing_required": ["a", "b"]},
        ),
    ],
    ids=["missing-only", "errors-only", "missing-wins"],
)
def test_ch13_strict_raises_with_code_and_precedence(
    missing: bool, wrong: bool, code: str, message: str, details: dict[str, Any]
) -> None:
    collection = _collection(variables=STRICT_COLLECTION_VARS)

    with pytest.raises(ManifestDiagnosticError) as exc_info:
        _resolve(
            overlay=_strict_overlay(missing, wrong),
            collection=collection,
            strict_required=True,
        )

    assert exc_info.value.code == code
    assert exc_info.value.message == message
    assert exc_info.value.details == details


def test_ch13_strict_clean_and_non_strict_do_not_raise() -> None:
    collection = _collection(variables=STRICT_COLLECTION_VARS)

    clean = _resolve(
        overlay=_strict_overlay(False, False), collection=collection, strict_required=True
    )
    lenient = _resolve(
        overlay=_strict_overlay(True, True), collection=collection, strict_required=False
    )

    assert clean.is_valid is True
    assert lenient.missing_required == ["a", "b"]
    assert lenient.errors == TYPE_ERRORS


# --- CH-14: log records (FR-7, NFR-5) -----------------------------------------------------

SECRET_VALUE = 987654


def _logged_inputs() -> dict[str, Any]:
    """Resolve kwargs with distinct per-provenance counts, missing and secret values."""
    collection = _collection(
        variables=[
            _var("d", default="dv"),
            _var("req", required=True),
            _var("req2", required=True),
            _var("pin", secret=True),
        ],
        presets={"dev": {"p": "pv", "p2": "pv2"}},
    )
    overlay = _overlay(
        overrides={"o": "ov", "o2": "ov2", "o3": "ov3"},
        secrets={"pin": SECRET_VALUE, "s2": "x", "s3": "y", "s4": "z"},
    )
    return {"overlay": overlay, "active_profile": "dev", "collection": collection}


def _records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """Return the records emitted by the resolver module logger."""
    return [r for r in caplog.records if r.name == LOGGER_NAME]


EXPECTED_LOGS = [
    (
        logging.DEBUG,
        "variable_resolution_completed total_resolved=10 default_count=1 profile_count=2 "
        "override_count=3 secret_count=4 missing_required_count=2 error_count=1",
    ),
    (
        logging.WARNING,
        "variable_resolution_missing_required missing_count=2 missing_names=['req', 'req2']",
    ),
    (
        logging.WARNING,
        "variable_resolution_validation_failed error_count=1 "
        "errors=[\"Variable 'pin' value [REDACTED] is not of expected type 'string'\"]",
    ),
]


def test_ch14_log_records_exact_order_level_and_redaction(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
        result = _resolve(**_logged_inputs())

    records = _records(caplog)
    assert [(r.levelno, r.getMessage()) for r in records] == EXPECTED_LOGS
    assert {r.funcName for r in records} == {"resolve"}
    assert all(str(SECRET_VALUE) not in r.getMessage() for r in records)
    assert list(result.provenance.values()) == (
        [DEFAULT] + [PROFILE] * 2 + [OVERRIDE] * 3 + [SECRET] * 4
    )


def test_ch14_logs_emitted_before_strict_raise(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
        with pytest.raises(ManifestDiagnosticError):
            _resolve(strict_required=True, **_logged_inputs())

    assert [(r.levelno, r.getMessage()) for r in _records(caplog)] == EXPECTED_LOGS


def test_ch14_clean_resolution_logs_only_completed(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
        _resolve(collection=_collection(variables=[_var("d", default="dv")]))

    assert [(r.levelno, r.getMessage()) for r in _records(caplog)] == [
        (
            logging.DEBUG,
            "variable_resolution_completed total_resolved=1 default_count=1 profile_count=0 "
            "override_count=0 secret_count=0 missing_required_count=0 error_count=0",
        )
    ]


# --- CH-15: resolve_context equivalence (AC-3) --------------------------------------------


def test_ch15_resolve_context_equals_resolve() -> None:
    manifest = _manifest(variables=[_var("m", default="md")], presets={"dev": {"svc.k": 1}})
    inputs = _logged_inputs()
    context = VariableResolutionContext(
        manifest=manifest,
        overlay=inputs["overlay"],
        active_profile="dev",
        collection=inputs["collection"],
        strict_required=False,
    )

    via_context = LibraryVariableResolver().resolve_context(context)
    direct = _resolve(manifest=manifest, **inputs)

    assert via_context == direct
    assert list(via_context.variables) == list(direct.variables)
    assert list(via_context.provenance) == list(direct.provenance)
