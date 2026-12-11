"""Measure per-function CC / ND and check them against the registry of caps (PYPOST-1717).

Two modes, both read-only and standard-library only:

* check (default): measure every function named in ``function-complexity-caps.toml`` and
  compare it with its caps. Exit 0 when every entry exists and stays within its caps, 1 when
  any entry exceeds a cap or no longer exists, 2 when the input is malformed.
* ``--report PATH``: print ``qualname, LOC, CC, ND`` for every function of one module, in
  source order. Exit 0, or 2 for a missing, nonexistent, or unparseable module.

The counting rules follow the PYPOST-1616 audit formulas; the rules the audit leaves open
(lambdas, nested ``def`` / ``class`` ownership, wildcard ``match`` arms, ``elif`` flatness) are
fixed in ``doc/dev/function_complexity_gate.md``. The rules cannot be configured.
"""

from __future__ import annotations

import argparse
import ast
import sys
import tomllib
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Final, Literal

REPO_ROOT: Final = Path(__file__).resolve().parents[1]
REGISTRY_NAME: Final = "function-complexity-caps.toml"
SCHEMA_VERSION: Final = 1

EXIT_OK: Final = 0
EXIT_VIOLATION: Final = 1
EXIT_ERROR: Final = 2

CHECK_PREFIX: Final = "check-complexity"
REPORT_PREFIX: Final = "complexity-report"
KEY_SEPARATOR: Final = "::"
LOCALS_SEGMENT: Final = "<locals>"
REPORT_HEADER: Final = ("qualname", "LOC", "CC", "ND")

Metric = Literal["CC", "ND"]
FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef

# Each node of these types adds +1 to CC (PYPOST-1616 audit formula).
_BRANCH_NODES: Final = (
    ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp, ast.Assert,
)
# Compound statements that open one nesting level for ND.
_NESTING_NODES: Final = (
    ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.TryStar, ast.With, ast.AsyncWith,
    ast.Match,
)
# Statements whose bodies form their own scope and are never owned by the enclosing function.
_SCOPE_NODES: Final = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


class GateError(ValueError):
    """Malformed input (registry, key, source, usage): the gate cannot run. Exit 2."""


@dataclass(frozen=True)
class FunctionMetrics:
    """Measured size and complexity of one ``def`` / ``async def``."""

    qualname: str
    lineno: int
    loc: int
    cc: int
    nd: int


@dataclass(frozen=True)
class Caps:
    """Registered upper bounds for one function."""

    cc: int
    nd: int


@dataclass(frozen=True)
class Violation:
    """One failed registry entry: a cap exceeded (``metric`` set) or the function not found."""

    key: str
    metric: Metric | None
    measured: int | None
    cap: int | None

    def render(self) -> str:
        """Return the fixed one-line form printed by the check mode."""
        if self.metric is None:
            return f"{self.key}: not found"
        return f"{self.key}: {self.metric} {self.measured} exceeds cap {self.cap}"


# --- Measurement --------------------------------------------------------------------------


def _argument_parts(args: ast.arguments) -> Iterator[ast.AST]:
    """Yield defaults and annotations of a signature (evaluated in the enclosing scope)."""
    yield from args.defaults
    yield from (default for default in args.kw_defaults if default is not None)
    every_arg = [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
    yield from (
        arg.annotation for arg in every_arg if arg is not None and arg.annotation is not None
    )


def _enclosing_scope_parts(node: ast.AST) -> Iterator[ast.AST]:
    """Yield the parts of a nested ``def`` / ``class`` that the enclosing scope evaluates."""
    if isinstance(node, ast.ClassDef):
        yield from node.decorator_list
        yield from node.bases
        yield from node.keywords
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        yield from node.decorator_list
        yield from _argument_parts(node.args)
        if node.returns is not None:
            yield node.returns


def _owned_nodes(function: FunctionNode) -> Iterator[ast.AST]:
    """Yield every node the function owns: its body minus nested ``def`` / ``class`` bodies.

    Lambda bodies stay with the function because a lambda has no qualname of its own.
    """
    pending: list[ast.AST] = list(function.body)
    while pending:
        node = pending.pop()
        yield node
        if isinstance(node, _SCOPE_NODES):
            pending.extend(_enclosing_scope_parts(node))
        else:
            pending.extend(ast.iter_child_nodes(node))


def _is_wildcard(case: ast.match_case) -> bool:
    """Return True only for an unguarded ``case _:`` arm."""
    pattern = case.pattern
    return (
        isinstance(pattern, ast.MatchAs) and pattern.pattern is None
        and pattern.name is None and case.guard is None
    )


def _cc_weight(node: ast.AST) -> int:
    """Return the CC increment one owned node contributes."""
    if isinstance(node, _BRANCH_NODES):
        return 1
    if isinstance(node, ast.comprehension):
        return len(node.ifs)
    if isinstance(node, ast.BoolOp):
        return len(node.values) - 1
    if isinstance(node, ast.match_case):
        return 0 if _is_wildcard(node) else 1
    return 0


def _cyclomatic(function: FunctionNode) -> int:
    """Return McCabe CC: 1 plus the weight of every owned node."""
    return 1 + sum(_cc_weight(node) for node in _owned_nodes(function))


def _is_elif(statement: ast.If) -> bool:
    """Return True when the ``orelse`` is an ``elif``: an ``If`` at the column of the ``if``.

    ``elif`` and ``else:`` + nested ``if`` give the same tree; only the column differs.
    """
    if len(statement.orelse) != 1:
        return False
    branch = statement.orelse[0]
    return isinstance(branch, ast.If) and branch.col_offset == statement.col_offset


def _child_blocks(statement: ast.stmt) -> list[list[ast.stmt]]:
    """Return the statement lists nested one level inside a compound statement."""
    if isinstance(statement, ast.Match):
        return [case.body for case in statement.cases]
    blocks = [getattr(statement, name, []) for name in ("body", "orelse", "finalbody")]
    blocks.extend(handler.body for handler in getattr(statement, "handlers", []))
    return blocks


def _statement_depth(statement: ast.stmt, depth: int) -> int:
    """Return the deepest nesting level reached by one statement placed at ``depth``."""
    if not isinstance(statement, _NESTING_NODES):
        return depth
    inner = depth + 1
    if isinstance(statement, ast.If) and _is_elif(statement):
        return max(_nesting(statement.body, inner), _nesting(statement.orelse, depth))
    return max(_nesting(block, inner) for block in _child_blocks(statement))


def _nesting(statements: Sequence[ast.stmt], depth: int) -> int:
    """Return the maximum ND over a statement list; nested scopes are not descended into."""
    return max((_statement_depth(stmt, depth) for stmt in statements), default=depth)


def _measure_function(function: FunctionNode, qualname: str) -> FunctionMetrics:
    """Measure one function node; LOC spans the ``def`` line to its last line."""
    end_lineno = function.end_lineno or function.lineno
    return FunctionMetrics(
        qualname=qualname,
        lineno=function.lineno,
        loc=end_lineno - function.lineno + 1,
        cc=_cyclomatic(function),
        nd=_nesting(function.body, 0),
    )


def _collect(node: ast.AST, scope: tuple[str, ...]) -> Iterator[FunctionMetrics]:
    """Yield metrics for every ``def`` below ``node`` in source order (parent before nested).

    ``scope`` holds the enclosing qualname segments, built as CPython builds ``__qualname__``:
    a class adds its name, a function adds its name and ``<locals>``.
    """
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield _measure_function(child, ".".join((*scope, child.name)))
            yield from _collect(child, (*scope, child.name, LOCALS_SEGMENT))
        elif isinstance(child, ast.ClassDef):
            yield from _collect(child, (*scope, child.name))
        else:
            yield from _collect(child, scope)


def measure_source(source: str, filename: str = "<unknown>") -> list[FunctionMetrics]:
    """Measure every function of a module source in source order (nested after parent).

    Raises:
        SyntaxError: The source does not parse.
    """
    return list(_collect(ast.parse(source, filename=filename), ()))


def _failure_reason(exc: Exception) -> str:
    """Describe a read or parse failure without absolute paths (deterministic output)."""
    if isinstance(exc, SyntaxError):
        return f"syntax error at line {exc.lineno}: {exc.msg}"
    if isinstance(exc, OSError):
        return exc.strerror or type(exc).__name__
    return str(exc)


def _measure_path(path: Path, label: str) -> list[FunctionMetrics]:
    """Read and measure ``path``; any input failure becomes a ``GateError`` naming ``label``."""
    try:
        return measure_source(path.read_text(encoding="utf-8"), filename=label)
    except (OSError, UnicodeDecodeError, SyntaxError) as exc:
        raise GateError(f"{label}: cannot measure: {_failure_reason(exc)}") from exc


def measure_file(path: Path) -> list[FunctionMetrics]:
    """Measure one file; unreadable, undecodable, or unparseable input raises ``GateError``."""
    return _measure_path(path, str(path))


# --- Registry -----------------------------------------------------------------------------


def _key_path_problem(path: str) -> str | None:
    """Return why a registry key path is invalid, or None when it is acceptable."""
    pure = PurePosixPath(path)
    if not path.endswith(".py"):
        return "path must name a .py file"
    if "\\" in path:
        return "path must use '/' separators"
    if pure.is_absolute():
        return "path must be relative to the repository root"
    if ".." in pure.parts:
        return "path must not contain '..'"
    if str(pure) != path:
        return "path must be normalized"
    return None


def _qualname_problem(qualname: str) -> str | None:
    """Return why a qualname is invalid, or None when it follows the ``__qualname__`` form."""
    segments = qualname.split(".")
    for index, segment in enumerate(segments):
        if segment == LOCALS_SEGMENT:
            inside = 0 < index < len(segments) - 1
            if not inside or segments[index - 1] == LOCALS_SEGMENT:
                return f"misplaced {LOCALS_SEGMENT} segment"
        elif not segment.isidentifier():
            return f"invalid qualname segment {segment!r}"
    return None


def parse_key(key: str) -> tuple[str, str]:
    """Split ``"<repo path>::<qualname>"`` into its parts.

    Raises:
        GateError: The key is malformed; the message names the key.
    """
    path, separator, qualname = key.partition(KEY_SEPARATOR)
    if not separator or KEY_SEPARATOR in qualname:
        problem: str | None = f"expected exactly one {KEY_SEPARATOR!r}"
    else:
        problem = _key_path_problem(path) or _qualname_problem(qualname)
    if problem:
        raise GateError(f"malformed registry key {key}: {problem}")
    return path, qualname


def _read_toml(path: Path) -> dict[str, Any]:
    """Parse the registry file; read and TOML errors become ``GateError`` naming the file."""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise GateError(f"{path.name}: cannot read: {_failure_reason(exc)}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise GateError(f"{path.name}: invalid TOML: {exc}") from exc


def _is_int(value: object) -> bool:
    """Return True for TOML integers (``bool`` is an ``int`` subclass and is rejected)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _functions_table(data: Mapping[str, Any], label: str) -> Mapping[str, Any]:
    """Validate the top level of the registry and return its ``functions`` table."""
    if set(data) != {"schema", "functions"}:
        raise GateError(f"{label}: top-level keys must be exactly 'schema' and 'functions'")
    if not _is_int(data["schema"]) or data["schema"] != SCHEMA_VERSION:
        raise GateError(f"{label}: schema must be the integer {SCHEMA_VERSION}")
    functions = data["functions"]
    if not isinstance(functions, dict) or not functions:
        raise GateError(f"{label}: 'functions' must be a non-empty table")
    return functions


def _parse_entry(key: str, entry: object) -> Caps:
    """Validate one ``[functions."<key>"]`` table and return its caps."""
    parse_key(key)
    if not isinstance(entry, dict) or set(entry) != {"cc", "nd"}:
        raise GateError(f"{key}: entry must have exactly the fields 'cc' and 'nd'")
    cc, nd = entry["cc"], entry["nd"]
    if not (_is_int(cc) and cc >= 1):
        raise GateError(f"{key}: cc must be an integer >= 1, got {cc!r}")
    if not (_is_int(nd) and nd >= 0):
        raise GateError(f"{key}: nd must be an integer >= 0, got {nd!r}")
    return Caps(cc=cc, nd=nd)


def load_registry(path: Path) -> dict[str, Caps]:
    """Load and strictly validate the registry of caps.

    Raises:
        GateError: The file is missing, unreadable, invalid TOML, or violates the schema;
            the message names the file or the offending key.
    """
    functions = _functions_table(_read_toml(path), path.name)
    return {key: _parse_entry(key, entry) for key, entry in functions.items()}


# --- Check --------------------------------------------------------------------------------


_MetricsCache = dict[str, list[FunctionMetrics] | None]


def _module_metrics(root: Path, path: str, cache: _MetricsCache) -> list[FunctionMetrics] | None:
    """Measure a registered module once; None when the file does not exist."""
    if path not in cache:
        source = root / path
        cache[path] = _measure_path(source, path) if source.is_file() else None
    return cache[path]


def _cap_violations(key: str, metrics: FunctionMetrics, caps: Caps) -> list[Violation]:
    """Return the CC violation (if any) followed by the ND violation (if any)."""
    pairs: tuple[tuple[Metric, int, int], ...] = (
        ("CC", metrics.cc, caps.cc),
        ("ND", metrics.nd, caps.nd),
    )
    return [Violation(key, name, value, cap) for name, value, cap in pairs if value > cap]


def _check_entry(key: str, caps: Caps, root: Path, cache: _MetricsCache) -> list[Violation]:
    """Check one registry entry; an ambiguous qualname raises ``GateError``."""
    path, qualname = parse_key(key)
    metrics = _module_metrics(root, path, cache) or []
    matches = [item for item in metrics if item.qualname == qualname]
    if not matches:
        return [Violation(key, None, None, None)]
    if len(matches) > 1:
        lines = ", ".join(str(item.lineno) for item in matches)
        raise GateError(f"{key}: qualname matches more than one def (lines {lines})")
    return _cap_violations(key, matches[0], caps)


def check_registry(registry: Mapping[str, Caps], root: Path) -> list[Violation]:
    """Measure every registered function under ``root``; return violations in key order.

    Raises:
        GateError: A key is malformed, a registered file does not parse, or a qualname
            matches more than one def.
    """
    cache: _MetricsCache = {}
    violations: list[Violation] = []
    for key in sorted(registry):
        violations.extend(_check_entry(key, registry[key], root, cache))
    return violations


# --- Report -------------------------------------------------------------------------------


def _report_row(width: int, cells: Sequence[object]) -> str:
    """Render one report line: qualname left-aligned, numbers right-aligned."""
    name, loc, cc, nd = (str(cell) for cell in cells)
    return f"{name:<{width}}  {loc:>5}  {cc:>4}  {nd:>4}"


def format_report(metrics: Sequence[FunctionMetrics]) -> str:
    """Render a header and one fixed-width row per function, in the given order."""
    width = max([len(REPORT_HEADER[0]), *(len(item.qualname) for item in metrics)])
    rows = [_report_row(width, REPORT_HEADER)]
    rows.extend(
        _report_row(width, (item.qualname, item.loc, item.cc, item.nd)) for item in metrics
    )
    return "\n".join(rows)


def _report_metrics(root: Path, module: str) -> list[FunctionMetrics]:
    """Resolve ``module`` against ``root`` and measure it; usage errors raise ``GateError``."""
    if not module:
        raise GateError("MODULE is required (make complexity-report MODULE=<path>)")
    path = root / module
    if not path.is_file():
        raise GateError(f"{module}: no such file")
    return _measure_path(path, module)


# --- CLI ----------------------------------------------------------------------------------


def _print_error(prefix: str, error: GateError) -> None:
    """Print ``<prefix>: error: <message>`` to stderr."""
    print(f"{prefix}: error: {error}", file=sys.stderr)  # noqa: T201 -- CLI diagnostics.


def run_check(root: Path, registry_path: Path) -> int:
    """Run the check mode and print violations plus a summary; return 0, 1, or 2."""
    try:
        registry = load_registry(registry_path)
        violations = check_registry(registry, root)
    except GateError as error:
        _print_error(CHECK_PREFIX, error)
        return EXIT_ERROR
    for violation in violations:
        print(violation.render())  # noqa: T201 -- the gate result is CLI output.
    summary = f"{len(registry)} entries checked, {len(violations)} violations"
    print(f"{CHECK_PREFIX}: {summary}")  # noqa: T201 -- the gate result is CLI output.
    return EXIT_VIOLATION if violations else EXIT_OK


def run_report(root: Path, module: str) -> int:
    """Print the metrics table of one module; return 0, or 2 on a usage error."""
    try:
        metrics = _report_metrics(root, module)
    except GateError as error:
        _print_error(REPORT_PREFIX, error)
        return EXIT_ERROR
    print(format_report(metrics))  # noqa: T201 -- the report is CLI output.
    return EXIT_OK


def _build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser (``--registry`` and ``--report`` are exclusive)."""
    parser = argparse.ArgumentParser(
        description="Check registered per-function CC / ND caps, or report one module.",
    )
    parser.add_argument(
        "--root", type=Path, default=REPO_ROOT,
        help="repository root that registry paths and --report paths are relative to",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--registry", type=Path, default=None,
        help=f"registry of caps (default: <root>/{REGISTRY_NAME})",
    )
    mode.add_argument("--report", metavar="PATH", help="print LOC / CC / ND for one module")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments and run the check (default) or report mode."""
    args = _build_parser().parse_args(argv)
    if args.report is not None:
        return run_report(args.root, args.report)
    return run_check(args.root, args.registry or args.root / REGISTRY_NAME)


if __name__ == "__main__":
    raise SystemExit(main())
