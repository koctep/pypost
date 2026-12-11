"""Per-function CC / ND complexity gate: calibration, rules, exit contract (PYPOST-1717)."""

from __future__ import annotations

import functools
import importlib.util
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.timeout(30)

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_function_complexity.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "complexity"
SUBPROCESS_TIMEOUT_S = 20


@functools.cache
def _gate() -> ModuleType:
    """Load the gate script; fail the calling test while it does not exist.

    Called in each test body (not a fixture), so a missing script reports every test as
    FAILED with one message instead of a setup ERROR. ``functools.cache`` does not cache
    the raised failure, only the loaded module.
    """
    if not SCRIPT.is_file():
        pytest.fail("scripts/check_function_complexity.py missing (PYPOST-1717 red)")
    spec = importlib.util.spec_from_file_location("check_function_complexity", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve annotations via sys.modules
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(spec.name, None)  # never leave a half-initialized module behind
        raise
    return module


def _measure(gate: ModuleType, source: str) -> dict[str, tuple[int, int]]:
    """Measure dedented ``source`` and map each qualname to its ``(CC, ND)``."""
    metrics = gate.measure_source(textwrap.dedent(source))
    return {m.qualname: (m.cc, m.nd) for m in metrics}


# --- Calibration over frozen ef032ce3 spans (AC-1, FR-1, FR-7) ---------------------------

CALIBRATION = [
    pytest.param(
        "variable_resolver_resolve.py.txt", "LibraryVariableResolver.resolve", 267, 79, 5,
        id="resolve",
    ),
    pytest.param(
        "mcp_process_supervisor_monitor_loop.py.txt", "McpProcessSupervisor._monitor_loop",
        340, 65, 10, id="monitor_loop",
    ),
    pytest.param(
        "mcp_worker_process_worker_main.py.txt", "worker_main", 209, 45, 5, id="worker_main",
    ),
    pytest.param(
        "mcp_servers_dialog_editor_init.py.txt", "_McpServerEditor.__init__", 229, 43, 4,
        id="editor_init",
    ),
    pytest.param(
        "mcp_server_registry_reconcile_references.py.txt",
        "MCPServerRegistry.reconcile_references", 169, 40, 4, id="reconcile_references",
    ),
    pytest.param(
        "websocket_transport_on_ssl_errors.py.txt", "QtWebSocketTransport._on_ssl_errors",
        63, 19, 6, id="on_ssl_errors",
    ),
]


@pytest.mark.parametrize(("fixture", "qualname", "loc", "cc", "nd"), CALIBRATION)
def test_calibration_reproduces_audit_values(
    fixture: str, qualname: str, loc: int, cc: int, nd: int,
) -> None:
    gate = _gate()
    metrics = {m.qualname: m for m in gate.measure_file(FIXTURES / fixture)}
    target = metrics[qualname]
    assert (target.loc, target.cc, target.nd) == (loc, cc, nd)


# Nested-def (CC, ND) measured in PYPOST-1717 Step 4 with `make complexity-report` on live code
# equal to ef032ce3; no audit value exists for nested defs.
NESTED_IN_FIXTURES = [
    pytest.param(
        "variable_resolver_resolve.py.txt",
        [
            "LibraryVariableResolver.resolve",
            "LibraryVariableResolver.resolve.<locals>.is_other_collection_var",
            "LibraryVariableResolver.resolve.<locals>._apply_entry",
        ],
        {
            "LibraryVariableResolver.resolve.<locals>.is_other_collection_var": (9, 2),
            "LibraryVariableResolver.resolve.<locals>._apply_entry": (7, 3),
        },
        id="resolve",
    ),
    pytest.param(
        "mcp_worker_process_worker_main.py.txt",
        ["worker_main", "worker_main.<locals>._send_ipc"],
        {"worker_main.<locals>._send_ipc": (2, 2)},
        id="worker_main",
    ),
]


@pytest.mark.parametrize(("fixture", "qualnames", "nested"), NESTED_IN_FIXTURES)
def test_fixture_nested_defs_are_measured_separately(
    fixture: str, qualnames: list[str], nested: dict[str, tuple[int, int]],
) -> None:
    gate = _gate()
    metrics = gate.measure_file(FIXTURES / fixture)
    assert [m.qualname for m in metrics] == qualnames
    assert {m.qualname: (m.cc, m.nd) for m in metrics if m.qualname in nested} == nested


# --- Synthetic counting rules (FR-2, D-3, D-4, D-5) ---------------------------------------

RULES = [
    # CC nodes
    pytest.param("def f():\n    pass\n", "f", 1, 0, id="baseline-pass"),
    pytest.param("def f(a):\n    if a:\n        pass\n", "f", 2, 1, id="if"),
    pytest.param("def f(a):\n    for x in a:\n        pass\n", "f", 2, 1, id="for"),
    pytest.param(
        "async def f(a):\n    async for x in a:\n        pass\n", "f", 2, 1, id="async-for",
    ),
    pytest.param("def f(a):\n    while a:\n        pass\n", "f", 2, 1, id="while"),
    pytest.param(
        "def f(a):\n    for x in a:\n        pass\n    else:\n        pass\n", "f", 2, 1,
        id="loop-else-adds-nothing",
    ),
    pytest.param(
        """
        def f():
            try:
                pass
            except ValueError:
                pass
            except KeyError:
                pass
            else:
                pass
            finally:
                pass
        """,
        "f", 3, 1, id="try-two-handlers",
    ),
    pytest.param(
        "def f():\n    try:\n        pass\n    except* ValueError:\n        pass\n", "f", 2, 1,
        id="except-star",
    ),
    pytest.param("def f(a):\n    assert a\n", "f", 2, 0, id="assert"),
    pytest.param("def f(a):\n    return 1 if a else 0\n", "f", 2, 0, id="ifexp"),
    # BoolOp: +(n - 1) per operator node
    pytest.param("def f(a, b, c):\n    return a and b and c\n", "f", 3, 0, id="boolop-n-1"),
    pytest.param(
        "def f(a, b, c):\n    return (a and b) or c\n", "f", 3, 0, id="boolop-nested",
    ),
    # Comprehension `if` filters
    pytest.param(
        "def f(a):\n    return [x for x in a if x if x > 1]\n", "f", 3, 0, id="listcomp-if",
    ),
    pytest.param(
        "def f(a):\n    return {x for x in a if x if x > 1}\n", "f", 3, 0, id="setcomp-if",
    ),
    pytest.param(
        "def f(a):\n    return {x: x for x in a if x if x > 1}\n", "f", 3, 0, id="dictcomp-if",
    ),
    pytest.param(
        "def f(a):\n    return list(x for x in a if x if x > 1)\n", "f", 3, 0, id="genexp-if",
    ),
    # match arms: unguarded `case _:` is the only wildcard
    pytest.param(
        """
        def f(a):
            match a:
                case 1:
                    pass
                case 2:
                    pass
                case _:
                    pass
        """,
        "f", 3, 1, id="match-wildcard-free",
    ),
    pytest.param(
        """
        def f(a, g):
            match a:
                case 1:
                    pass
                case _ if g:
                    pass
        """,
        "f", 3, 1, id="match-guarded-wildcard-counts",
    ),
    pytest.param(
        """
        def f(a):
            match a:
                case 1:
                    pass
                case x:
                    pass
        """,
        "f", 3, 1, id="match-capture-counts",
    ),
    # elif chain is flat; `else:` + nested `if` is deeper
    pytest.param(
        """
        def f(a, b, c):
            if a:
                pass
            elif b:
                pass
            elif c:
                pass
            else:
                pass
        """,
        "f", 4, 1, id="elif-flat",
    ),
    pytest.param(
        """
        def f(a, b):
            if a:
                pass
            else:
                if b:
                    pass
        """,
        "f", 3, 2, id="else-if-nested",
    ),
    # ND constructs nested twice
    pytest.param(
        "def f(a, b):\n    if a:\n        if b:\n            pass\n", "f", 3, 2, id="nd-if",
    ),
    pytest.param(
        "def f(a):\n    for x in a:\n        for y in x:\n            pass\n", "f", 3, 2,
        id="nd-for",
    ),
    pytest.param(
        "async def f(a):\n    async for x in a:\n        async for y in x:\n            pass\n",
        "f", 3, 2, id="nd-async-for",
    ),
    pytest.param(
        "def f(a, b):\n    while a:\n        while b:\n            pass\n", "f", 3, 2,
        id="nd-while",
    ),
    pytest.param(
        """
        def f():
            try:
                try:
                    pass
                finally:
                    pass
            finally:
                pass
        """,
        "f", 1, 2, id="nd-try",
    ),
    pytest.param(
        """
        def f():
            try:
                try:
                    pass
                except* ValueError:
                    pass
            except* KeyError:
                pass
        """,
        "f", 3, 2, id="nd-trystar",
    ),
    pytest.param(
        "def f(a, b):\n    with a:\n        with b:\n            pass\n", "f", 1, 2,
        id="nd-with",
    ),
    pytest.param(
        "async def f(a, b):\n    async with a:\n        async with b:\n            pass\n",
        "f", 1, 2, id="nd-async-with",
    ),
    pytest.param(
        """
        def f(a, b):
            match a:
                case 1:
                    match b:
                        case 2:
                            pass
        """,
        "f", 3, 2, id="nd-match",
    ),
    # Nested def / class isolation and evaluation scope
    pytest.param(
        """
        def f(a):
            if a:
                def g(b):
                    if b:
                        if b > 1:
                            pass
                return g
        """,
        "f", 2, 1, id="nested-def-excluded-from-parent",
    ),
    pytest.param(
        """
        def f(a):
            if a:
                def g(b):
                    if b:
                        if b > 1:
                            pass
                return g
        """,
        "f.<locals>.g", 3, 2, id="nested-def-measured-alone",
    ),
    pytest.param(
        """
        def f(a):
            class C:
                x = 1 if a else 2

                def m(self, b):
                    while b:
                        pass
            return C
        """,
        "f", 1, 0, id="nested-class-body-excluded",
    ),
    pytest.param(
        """
        def f(a):
            class C:
                def m(self, b):
                    while b:
                        pass
            return C
        """,
        "f.<locals>.C.m", 2, 1, id="nested-class-method-qualname",
    ),
    pytest.param(
        """
        def f(a):
            @deco(1 if a else 2)
            def g(b=a or None):
                return b
            return g
        """,
        "f", 3, 0, id="nested-decorator-default-count-to-parent",
    ),
    pytest.param(
        """
        def f(a):
            @deco(1 if a else 2)
            def g(b=a or None):
                return b
            return g
        """,
        "f.<locals>.g", 1, 0, id="decorator-default-not-own",
    ),
    pytest.param(
        "@deco(1 if x else 2)\ndef h(b=x or None):\n    return b\n", "h", 1, 0,
        id="module-level-decorator-default-not-own",
    ),
    # Lambda bodies belong to the innermost enclosing def and add no ND
    pytest.param(
        "def f(items):\n    return sorted(items, key=lambda k: 1 if k else 0)\n", "f", 2, 0,
        id="lambda-body-counts-to-enclosing",
    ),
    pytest.param(
        """
        def f(a):
            if a:
                g = lambda k: [x for x in k if x]
                return g
        """,
        "f", 3, 1, id="lambda-adds-no-nd",
    ),
]


@pytest.mark.parametrize(("source", "qualname", "cc", "nd"), RULES)
def test_counting_rule(source: str, qualname: str, cc: int, nd: int) -> None:
    gate = _gate()
    assert _measure(gate, source)[qualname] == (cc, nd)


def test_lambda_yields_no_function_entry() -> None:
    gate = _gate()
    source = "def f(items):\n    return sorted(items, key=lambda k: 1 if k else 0)\n"
    assert list(_measure(gate, source)) == ["f"]


def test_qualnames_lineno_and_loc_follow_source_order() -> None:
    gate = _gate()
    source = textwrap.dedent(
        """\
        class A:
            class B:
                def m(self):
                    def inner():
                        pass
                    return inner

            @staticmethod
            async def n():
                pass


        def top():
            pass
        """
    )
    rows = [(m.qualname, m.lineno, m.loc) for m in gate.measure_source(source)]
    assert rows == [
        ("A.B.m", 3, 4),
        ("A.B.m.<locals>.inner", 4, 2),
        ("A.n", 9, 2),
        ("top", 13, 2),
    ]


def test_measure_source_raises_syntax_error() -> None:
    gate = _gate()
    with pytest.raises(SyntaxError):
        gate.measure_source("def f(:\n    pass\n")


@pytest.mark.parametrize("content", [None, "def f(:\n"], ids=["missing", "unparseable"])
def test_measure_file_wraps_input_errors(tmp_path: Path, content: str | None) -> None:
    gate = _gate()
    path = tmp_path / "broken.py"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    with pytest.raises(gate.GateError, match="broken.py"):
        gate.measure_file(path)


# --- Registry keys and violations ---------------------------------------------------------

def test_parse_key_splits_path_and_qualname() -> None:
    gate = _gate()
    assert gate.parse_key("pkg/mod.py::A.f.<locals>.g") == ("pkg/mod.py", "A.f.<locals>.g")


@pytest.mark.parametrize(
    "key",
    [
        "pkg/mod.py:A.f",
        "pkg/mod.py::",
        "::f",
        "pkg/mod.txt::f",
        "/abs/mod.py::f",
        "../mod.py::f",
        "pkg\\mod.py::f",
        "pkg/mod.py::A..f",
        "pkg/mod.py::<locals>.f",
        "pkg/mod.py::f.<locals>",
        "pkg/mod.py::f.<locals>.<locals>.g",
        "pkg/mod.py::1f",
    ],
)
def test_parse_key_rejects_malformed_key(key: str) -> None:
    gate = _gate()
    with pytest.raises(gate.GateError):
        gate.parse_key(key)


def test_violation_render_formats() -> None:
    gate = _gate()
    assert gate.Violation("a.py::f", "CC", 17, 14).render() == "a.py::f: CC 17 exceeds cap 14"
    assert gate.Violation("a.py::f", "ND", 4, 3).render() == "a.py::f: ND 4 exceeds cap 3"
    assert gate.Violation("a.py::g", None, None, None).render() == "a.py::g: not found"


# --- Check mode: exit contract against tmp_path registries (FR-3, FR-7) -------------------

SAMPLE_MODULE = """\
class A:
    def f(self, a, b):
        if a:
            if b:
                return 1
        return 0


def g(x):
    return x
"""


def _entry(key: str, cc: int, nd: int) -> str:
    """Render one ``[functions."<key>"]`` registry table."""
    return f'[functions."{key}"]\ncc = {cc}\nnd = {nd}\n\n'


def _workspace(tmp_path: Path, registry_body: str) -> Path:
    """Write ``pkg/mod.py`` and ``caps.toml`` under ``tmp_path``; return the registry path."""
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "mod.py").write_text(SAMPLE_MODULE, encoding="utf-8")
    registry = tmp_path / "caps.toml"
    registry.write_text(registry_body, encoding="utf-8")
    return registry


def _check(gate: ModuleType, root: Path, registry: Path) -> int:
    """Run the check mode in-process and return its exit status."""
    return gate.main(["--root", str(root), "--registry", str(registry)])


def test_live_registry_is_valid() -> None:
    """The checked-in registry passes the schema and caps only production functions (FR-6)."""
    gate = _gate()
    registry = gate.load_registry(REPO_ROOT / gate.REGISTRY_NAME)
    assert registry
    assert all(key.startswith("pypost/") for key in registry)


def test_load_registry_returns_caps(tmp_path: Path) -> None:
    gate = _gate()
    registry = _workspace(tmp_path, "schema = 1\n\n" + _entry("pkg/mod.py::A.f", 3, 2))
    assert gate.load_registry(registry) == {"pkg/mod.py::A.f": gate.Caps(cc=3, nd=2)}


@pytest.mark.parametrize(("cc_cap", "nd_cap"), [(3, 2), (14, 3)], ids=["equal", "below-cap"])
def test_check_within_caps_exits_0_with_summary_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], cc_cap: int, nd_cap: int,
) -> None:
    gate = _gate()
    body = "schema = 1\n\n" + _entry("pkg/mod.py::A.f", cc_cap, nd_cap)
    body += _entry("pkg/mod.py::g", 1, 0)
    registry = _workspace(tmp_path, body)
    source = tmp_path / "pkg" / "mod.py"
    before = (registry.read_bytes(), source.read_bytes())
    assert _check(gate, tmp_path, registry) == 0
    captured = capsys.readouterr()
    assert captured.out == "check-complexity: 2 entries checked, 0 violations\n"
    assert captured.err == ""
    assert (registry.read_bytes(), source.read_bytes()) == before


@pytest.mark.parametrize(
    ("entry", "line"),
    [
        pytest.param(
            _entry("pkg/mod.py::A.f", 2, 2), "pkg/mod.py::A.f: CC 3 exceeds cap 2",
            id="cc-exceeded",
        ),
        pytest.param(
            _entry("pkg/mod.py::A.f", 3, 1), "pkg/mod.py::A.f: ND 2 exceeds cap 1",
            id="nd-exceeded",
        ),
        pytest.param(
            _entry("pkg/mod.py::A.gone", 5, 3), "pkg/mod.py::A.gone: not found",
            id="missing-qualname",
        ),
        pytest.param(
            _entry("pkg/missing.py::f", 5, 3), "pkg/missing.py::f: not found",
            id="missing-file",
        ),
    ],
)
def test_check_single_violation_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], entry: str, line: str,
) -> None:
    gate = _gate()
    registry = _workspace(tmp_path, "schema = 1\n\n" + _entry("pkg/mod.py::g", 1, 0) + entry)
    assert _check(gate, tmp_path, registry) == 1
    captured = capsys.readouterr()
    assert captured.out == f"{line}\ncheck-complexity: 2 entries checked, 1 violations\n"


def test_check_reports_every_violation_in_key_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    gate = _gate()
    body = "schema = 1\n\n" + _entry("pkg/mod.py::gone", 5, 3)
    body += _entry("pkg/mod.py::g", 1, 0)
    body += _entry("pkg/mod.py::A.f", 2, 1)
    body += _entry("pkg/missing.py::f", 5, 3)
    registry = _workspace(tmp_path, body)
    assert _check(gate, tmp_path, registry) == 1
    assert capsys.readouterr().out == (
        "pkg/missing.py::f: not found\n"
        "pkg/mod.py::A.f: CC 3 exceeds cap 2\n"
        "pkg/mod.py::A.f: ND 2 exceeds cap 1\n"
        "pkg/mod.py::gone: not found\n"
        "check-complexity: 4 entries checked, 4 violations\n"
    )


def test_check_output_is_deterministic(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    gate = _gate()
    body = "schema = 1\n\n" + _entry("pkg/mod.py::A.f", 2, 1) + _entry("pkg/x.py::f", 1, 0)
    registry = _workspace(tmp_path, body)
    assert _check(gate, tmp_path, registry) == 1
    first = capsys.readouterr()
    assert _check(gate, tmp_path, registry) == 1
    assert capsys.readouterr() == first


DUPLICATE_SOURCES = [
    pytest.param(
        """\
        class P:
            @property
            def v(self):
                return 1

            @v.setter
            def v(self, value):
                pass
        """,
        "P.v", (3, 7), id="property-pair",
    ),
    pytest.param(
        """\
        if FLAG:
            def h():
                pass
        else:
            def h():
                return 1
        """,
        "h", (2, 5), id="conditional-def",
    ),
]


@pytest.mark.parametrize(("source", "qualname", "lines"), DUPLICATE_SOURCES)
def test_check_duplicate_qualname_exits_2_before_violations(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
    source: str, qualname: str, lines: tuple[int, int],
) -> None:
    gate = _gate()
    key = f"pkg/zdup.py::{qualname}"
    body = "schema = 1\n\n" + _entry("pkg/mod.py::A.f", 1, 0) + _entry(key, 5, 3)
    registry = _workspace(tmp_path, body)
    (tmp_path / "pkg" / "zdup.py").write_text(textwrap.dedent(source), encoding="utf-8")
    assert _check(gate, tmp_path, registry) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("check-complexity: error:")
    assert key in captured.err
    assert re.search(rf"\b{lines[0]}\b.*\b{lines[1]}\b", captured.err)


MALFORMED_REGISTRIES = [
    pytest.param(
        "schema = 1\n\n" + _entry("pkg/mod.py:A.f", 5, 3), "pkg/mod.py:A.f",
        id="malformed-key",
    ),
    pytest.param(
        "schema = 1\n\n" + _entry("pkg/bad.py::f", 5, 3), "pkg/bad.py", id="unparseable-file",
    ),
    pytest.param("schema = 2\n\n" + _entry("pkg/mod.py::g", 1, 0), "caps.toml", id="bad-schema"),
    pytest.param(_entry("pkg/mod.py::g", 1, 0), "caps.toml", id="missing-schema"),
    pytest.param(
        'schema = 1\nextra = "x"\n\n' + _entry("pkg/mod.py::g", 1, 0), "caps.toml",
        id="extra-top-level-key",
    ),
    pytest.param("schema = 1\n\n[functions]\n", "caps.toml", id="empty-functions"),
    pytest.param(
        'schema = 1\n\n[functions."pkg/mod.py::g"]\ncc = 1\nnd = 0\nnote = "x"\n',
        "pkg/mod.py::g", id="extra-field",
    ),
    pytest.param(
        'schema = 1\n\n[functions."pkg/mod.py::g"]\ncc = 1\n', "pkg/mod.py::g",
        id="missing-field",
    ),
    pytest.param(
        'schema = 1\n\n[functions."pkg/mod.py::g"]\ncc = true\nnd = 0\n', "pkg/mod.py::g",
        id="bool-cap",
    ),
    pytest.param(
        'schema = 1\n\n[functions."pkg/mod.py::g"]\ncc = 1\nnd = -1\n', "pkg/mod.py::g",
        id="negative-nd",
    ),
    pytest.param(
        'schema = 1\n\n[functions."pkg/mod.py::g"]\ncc = 0\nnd = 0\n', "pkg/mod.py::g",
        id="zero-cc",
    ),
    pytest.param(
        "schema = 1\n\n" + _entry("pkg/mod.py::g", 1, 0) + _entry("pkg/mod.py::g", 1, 0),
        "caps.toml", id="toml-duplicate-key",
    ),
    pytest.param("schema = 1\n[functions\n", "caps.toml", id="toml-syntax"),
]


@pytest.mark.parametrize(("body", "fragment"), MALFORMED_REGISTRIES)
def test_check_malformed_input_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], body: str, fragment: str,
) -> None:
    gate = _gate()
    registry = _workspace(tmp_path, body)
    (tmp_path / "pkg" / "bad.py").write_text("def f(:\n", encoding="utf-8")
    assert _check(gate, tmp_path, registry) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("check-complexity: error:")
    assert fragment in captured.err


def test_check_missing_registry_file_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    gate = _gate()
    assert _check(gate, tmp_path, tmp_path / "absent.toml") == 2
    captured = capsys.readouterr()
    assert captured.err.startswith("check-complexity: error:")
    assert "absent.toml" in captured.err


def test_report_and_registry_options_are_mutually_exclusive(tmp_path: Path) -> None:
    gate = _gate()
    registry = _workspace(tmp_path, "schema = 1\n\n" + _entry("pkg/mod.py::g", 1, 0))
    with pytest.raises(SystemExit) as excinfo:
        gate.main(["--registry", str(registry), "--report", "pkg/mod.py"])
    assert excinfo.value.code == 2


@pytest.mark.parametrize(
    ("cc_cap", "expected"), [(3, 0), (2, 1)], ids=["process-exit-0", "process-exit-1"],
)
def test_script_process_exit_status(tmp_path: Path, cc_cap: int, expected: int) -> None:
    _gate()  # fails with the red message while the script is missing
    registry = _workspace(tmp_path, "schema = 1\n\n" + _entry("pkg/mod.py::A.f", cc_cap, 2))
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path), "--registry", str(registry)],
        capture_output=True, text=True, timeout=SUBPROCESS_TIMEOUT_S, check=False,
        cwd=tmp_path,
    )
    assert result.returncode == expected
    assert result.stdout.splitlines()[-1] == (
        f"check-complexity: 1 entries checked, {expected} violations"
    )


# --- Report mode (FR-4) -------------------------------------------------------------------

REPORT_MODULE = """\
class A:
    def f(self, a):
        def inner(b):
            return b or a
        if a:
            return inner
        return None


def g(x):
    while x:
        x -= 1
    return x
"""


def test_report_rows_in_source_order_without_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    gate = _gate()
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "rep.py").write_text(REPORT_MODULE, encoding="utf-8")
    (tmp_path / gate.REGISTRY_NAME).write_text("not = [valid toml\n", encoding="utf-8")
    assert gate.main(["--root", str(tmp_path), "--report", "pkg/rep.py"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split() == ["qualname", "LOC", "CC", "ND"]
    assert [line.split() for line in lines[1:]] == [
        ["A.f", "6", "2", "1"],
        ["A.f.<locals>.inner", "2", "2", "0"],
        ["g", "4", "2", "1"],
    ]
    assert len({len(line) for line in lines}) == 1


@pytest.mark.parametrize(
    ("module", "fragment"),
    [
        pytest.param("", "MODULE is required", id="empty-module"),
        pytest.param("pkg/nope.py", "pkg/nope.py", id="nonexistent-path"),
        pytest.param("pkg/bad.py", "pkg/bad.py", id="unparseable-file"),
    ],
)
def test_report_bad_module_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], module: str, fragment: str,
) -> None:
    gate = _gate()
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "bad.py").write_text("def f(:\n", encoding="utf-8")
    assert gate.main(["--root", str(tmp_path), "--report", module]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("complexity-report: error:")
    assert fragment in captured.err
