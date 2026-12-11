"""3-tier effective variable resolution engine (PYPOST-1221).

Resolves effective runtime variables following the precedence hierarchy:
Layer 1: Manifest & Collection Defaults
Layer 2: Active Preset Profile
Layer 3: Local Overlay Secrets and Overrides

Performs type validation and required variable / secret checks with provenance tracking.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Tuple

from pypost.models.collection_variable import (
    CollectionVariable,
    validate_variable_value,
)
from pypost.models.library_manifest import (
    LibraryManifest,
    LocalLibraryOverlay,
    ManifestDiagnosticError,
    ResolvedVariable,
    VariableProvenance,
    VariableResolutionContext,
    VariableResolutionResult,
)
from pypost.models.models import Collection

logger = logging.getLogger(__name__)

__all__ = [
    "LibraryVariableResolver",
    "resolve_detailed_variables",
    "resolve_effective_variables",
]


class LibraryVariableResolver:
    """Evaluates effective variables across manifest, profile, and local overlay layers."""

    def resolve(
        self,
        manifest: Optional[LibraryManifest] = None,
        overlay: Optional[LocalLibraryOverlay] = None,
        active_profile: Optional[str] = None,
        collection: Optional[Collection] = None,
        strict_required: bool = False,
    ) -> VariableResolutionResult:
        """Resolve effective variables following the 3-tier precedence hierarchy.

        Args:
            manifest: The library manifest descriptor.
            overlay: Local user overlay containing secrets and overrides.
            active_profile: Name of active preset profile (overrides overlay.active_profile).
            collection: Optional single collection instance for collection-level defaults.
            strict_required: If True, raises ManifestDiagnosticError for missing
                required variables.

        Returns:
            VariableResolutionResult: Effective variables, provenance, and diagnostic status.
        """
        scope = _build_scope(manifest, collection)
        acc = _LayerAccumulator(scope)
        schemas = _collect_schemas(manifest, collection, scope)
        _apply_defaults(acc, manifest, collection)
        profile_name = _select_profile(active_profile, overlay)
        _apply_profile_layer(acc, manifest, collection, profile_name)
        _apply_overlay_layer(acc, overlay)
        variables = acc.variables
        provenance = acc.provenance

        errors, missing_required = _validate(schemas, variables)
        default_count, profile_count, override_count, secret_count = _provenance_counts(
            provenance
        )

        logger.debug(
            "variable_resolution_completed total_resolved=%d default_count=%d "
            "profile_count=%d override_count=%d secret_count=%d "
            "missing_required_count=%d error_count=%d",
            len(variables),
            default_count,
            profile_count,
            override_count,
            secret_count,
            len(missing_required),
            len(errors),
        )

        if missing_required:
            logger.warning(
                "variable_resolution_missing_required missing_count=%d missing_names=%s",
                len(missing_required),
                missing_required,
            )

        if errors:
            logger.warning(
                "variable_resolution_validation_failed error_count=%d errors=%s",
                len(errors),
                errors,
            )

        result = VariableResolutionResult(
            variables=variables,
            provenance=provenance,
            missing_required=missing_required,
            errors=errors,
        )

        if strict_required:
            _raise_if_strict(missing_required, errors)

        return result

    def resolve_context(
        self, context: VariableResolutionContext
    ) -> VariableResolutionResult:
        """Resolve effective variables from a VariableResolutionContext object."""
        return self.resolve(
            manifest=context.manifest,
            overlay=context.overlay,
            active_profile=context.active_profile,
            collection=context.collection,
            strict_required=context.strict_required,
        )


@dataclass(frozen=True)
class _CollectionScope:
    """Namespace filter of one resolution: own and other-collection prefixes."""

    has_collection: bool
    var_names: set[str]
    prefixes: set[str]
    other_prefixes: set[str]

    def is_other_collection_var(self, key: str) -> bool:
        """Return True when ``key`` belongs to another collection of the library."""
        if not self.has_collection:
            return False
        if key in self.var_names:
            return False
        if "." in key:
            prefix, _, _ = key.partition(".")
            if prefix in self.prefixes:
                return False
            return True
        for other in self.other_prefixes:
            if key == other:
                return True
            if key.startswith(f"{other}_") or key.startswith(f"{other}-"):
                return True
        return False


@dataclass
class _LayerAccumulator:
    """Ordered ``variables`` / ``provenance`` writes of the mapping layers."""

    scope: _CollectionScope
    variables: Dict[str, Any] = field(default_factory=dict)
    provenance: Dict[str, VariableProvenance] = field(default_factory=dict)

    def apply(self, k: str, v: Any, prov: VariableProvenance) -> None:
        """Write one entry, honouring the collection namespace filter."""
        if self.scope.is_other_collection_var(k):
            return
        if "." in k and self.scope.prefixes:
            prefix, _, var_name = k.partition(".")
            if prefix in self.scope.prefixes:
                self.variables[k] = v
                self.provenance[k] = prov
                if var_name:
                    self.variables[var_name] = v
                    self.provenance[var_name] = prov
            elif k in self.scope.var_names:
                self.variables[k] = v
                self.provenance[k] = prov
        else:
            self.variables[k] = v
            self.provenance[k] = prov

    def apply_mapping(self, mapping: Mapping[str, Any], prov: VariableProvenance) -> None:
        """Apply every entry of ``mapping``, undotted keys first (stable order)."""
        for k in sorted(mapping.keys(), key=lambda key: (1 if "." in key else 0)):
            self.apply(k, mapping[k], prov)


def _collection_variables(collection: Optional[Collection]) -> list[CollectionVariable]:
    """Return the collection's variables, or ``[]`` for a missing or duck-typed collection."""
    if collection and hasattr(collection, "variables") and collection.variables:
        return collection.variables
    return []


def _own_prefixes(col_name: Optional[str], col_id: Optional[str]) -> set[str]:
    """Build the own-collection prefix variants from the collection name and id."""
    prefixes: set[str] = set()
    if col_name:
        prefixes.add(col_name)
        prefixes.add(col_name.lower())
        prefixes.add(col_name.lower().replace(" ", "_"))
        prefixes.add(col_name.lower().replace(" ", "-"))
    if col_id:
        prefixes.add(col_id)
        prefixes.add(col_id.lower())
        if col_id.lower().startswith("col-"):
            prefixes.add(col_id[4:].lower())
        if col_id.lower().startswith("col_"):
            prefixes.add(col_id[4:].lower())
    return prefixes


def _stem_is_own(
    stem: str, prefixes: set[str], col_name: Optional[str], col_id: Optional[str]
) -> bool:
    """Return True when a manifest collection stem names the current collection."""
    if stem in prefixes:
        return True
    if col_name and stem in col_name.lower():
        return True
    if col_id and stem in col_id.lower():
        return True
    return False


def _add_stem_variants(target: set[str], stem: str) -> None:
    """Add ``stem`` and its ``-`` / ``_`` variants to ``target``."""
    target.add(stem)
    target.add(stem.replace("-", "_"))
    target.add(stem.replace("_", "-"))


def _partition_manifest_stems(
    manifest: Optional[LibraryManifest],
    has_collection: bool,
    col_name: Optional[str],
    col_id: Optional[str],
    prefixes: set[str],
) -> set[str]:
    """Add own stem variants to ``prefixes`` in place; return other-collection stem variants."""
    other_prefixes: set[str] = set()
    if not (manifest and manifest.collections):
        return other_prefixes
    for coll_path in manifest.collections:
        stem = Path(coll_path).stem.lower()
        matches_current = has_collection and _stem_is_own(stem, prefixes, col_name, col_id)
        if matches_current:
            _add_stem_variants(prefixes, stem)
        elif has_collection:
            _add_stem_variants(other_prefixes, stem)
    return other_prefixes


def _build_scope(
    manifest: Optional[LibraryManifest], collection: Optional[Collection]
) -> _CollectionScope:
    """Build the namespace filter for one resolution."""
    var_names = {var.name for var in _collection_variables(collection)}
    has_collection = bool(collection)
    col_name: Optional[str] = None
    col_id: Optional[str] = None
    if collection:
        col_name = getattr(collection, "name", "")
        col_id = getattr(collection, "id", "")
    prefixes = _own_prefixes(col_name, col_id)
    other_prefixes = _partition_manifest_stems(
        manifest, has_collection, col_name, col_id, prefixes
    )
    return _CollectionScope(has_collection, var_names, prefixes, other_prefixes)


def _collect_schemas(
    manifest: Optional[LibraryManifest],
    collection: Optional[Collection],
    scope: _CollectionScope,
) -> Dict[str, CollectionVariable]:
    """Collect manifest schemas (minus other-collection names), then collection schemas."""
    schemas: Dict[str, CollectionVariable] = {}
    if manifest and manifest.variables:
        for var in manifest.variables:
            if not scope.is_other_collection_var(var.name):
                schemas[var.name] = var
    for var in _collection_variables(collection):
        schemas[var.name] = var
    return schemas


def _apply_defaults(
    acc: _LayerAccumulator,
    manifest: Optional[LibraryManifest],
    collection: Optional[Collection],
) -> None:
    """Layer 1: manifest defaults (filtered), then collection defaults."""
    if manifest and manifest.variables:
        for var in manifest.variables:
            if acc.scope.is_other_collection_var(var.name):
                continue
            if var.default is not None:
                acc.variables[var.name] = var.default
                acc.provenance[var.name] = VariableProvenance.DEFAULT
    for var in _collection_variables(collection):
        if var.default is not None:
            acc.variables[var.name] = var.default
            acc.provenance[var.name] = VariableProvenance.DEFAULT


def _select_profile(
    active_profile: Optional[str], overlay: Optional[LocalLibraryOverlay]
) -> Optional[str]:
    """Return the explicit profile when given, else the overlay's active profile."""
    return (
        active_profile
        if active_profile is not None
        else (overlay.active_profile if overlay else None)
    )


def _apply_profile_layer(
    acc: _LayerAccumulator,
    manifest: Optional[LibraryManifest],
    collection: Optional[Collection],
    profile_name: Optional[str],
) -> None:
    """Layer 2: manifest preset, then collection preset, of the selected profile."""
    if not profile_name:
        return
    if manifest and manifest.presets and profile_name in manifest.presets:
        manifest_preset_vars = manifest.presets[profile_name]
        if isinstance(manifest_preset_vars, dict):
            acc.apply_mapping(manifest_preset_vars, VariableProvenance.PROFILE)
    if collection and hasattr(collection, "presets") and collection.presets:
        if profile_name in collection.presets:
            col_preset_vars = collection.presets[profile_name]
            if isinstance(col_preset_vars, dict):
                acc.apply_mapping(col_preset_vars, VariableProvenance.PROFILE)


def _apply_overlay_layer(acc: _LayerAccumulator, overlay: Optional[LocalLibraryOverlay]) -> None:
    """Layer 3: local overrides, then local secrets."""
    if not overlay:
        return
    if overlay.overrides:
        acc.apply_mapping(overlay.overrides, VariableProvenance.LOCAL_OVERRIDE)
    if overlay.secrets:
        acc.apply_mapping(overlay.secrets, VariableProvenance.LOCAL_SECRET)


def _validate(
    schemas: Dict[str, CollectionVariable], variables: Dict[str, Any]
) -> Tuple[list[str], list[str]]:
    """Return ``(errors, missing_required)``; secret-schema values are redacted."""
    errors: list[str] = []
    missing_required: list[str] = []
    for name, schema in schemas.items():
        if name in variables:
            val = variables[name]
            if val is not None and not validate_variable_value(val, schema.type):
                val_repr = "[REDACTED]" if schema.secret else repr(val)
                errors.append(
                    f"Variable '{name}' value {val_repr} is not of expected "
                    f"type '{schema.type}'"
                )
        if schema.required:
            val = variables.get(name)
            if val is None or val == "":
                missing_required.append(name)
    return errors, missing_required


def _provenance_counts(
    provenance: Dict[str, VariableProvenance],
) -> Tuple[int, int, int, int]:
    """Return the (default, profile, override, secret) provenance counts."""
    default_count = sum(1 for p in provenance.values() if p == VariableProvenance.DEFAULT)
    profile_count = sum(1 for p in provenance.values() if p == VariableProvenance.PROFILE)
    override_count = sum(
        1 for p in provenance.values() if p == VariableProvenance.LOCAL_OVERRIDE
    )
    secret_count = sum(1 for p in provenance.values() if p == VariableProvenance.LOCAL_SECRET)
    return default_count, profile_count, override_count, secret_count


def _raise_if_strict(missing_required: list[str], errors: list[str]) -> None:
    """Raise ManifestDiagnosticError: missing required first, then type mismatches."""
    if missing_required:
        raise ManifestDiagnosticError(
            code="MISSING_REQUIRED_SECRET",
            message=f"Missing required variables or secrets: {', '.join(missing_required)}",
            details={"missing_required": missing_required},
        )
    if errors:
        raise ManifestDiagnosticError(
            code="TYPE_MISMATCH",
            message=f"Variable validation failed: {'; '.join(errors)}",
            details={"errors": errors},
        )


def resolve_effective_variables(
    collection: Optional[Collection] = None,
    manifest: Optional[LibraryManifest] = None,
    active_profile: Optional[str] = None,
    overlay: Optional[LocalLibraryOverlay] = None,
) -> dict[str, Any]:
    """Resolve flat effective variable dictionary for request execution."""
    resolver = LibraryVariableResolver()
    result = resolver.resolve(
        manifest=manifest,
        overlay=overlay,
        active_profile=active_profile,
        collection=collection,
        strict_required=False,
    )
    return result.variables


def resolve_detailed_variables(
    collection: Optional[Collection] = None,
    manifest: Optional[LibraryManifest] = None,
    active_profile: Optional[str] = None,
    overlay: Optional[LocalLibraryOverlay] = None,
) -> dict[str, ResolvedVariable]:
    """Resolve detailed ResolvedVariable objects with origins and secret metadata."""
    resolver = LibraryVariableResolver()
    result = resolver.resolve(
        manifest=manifest,
        overlay=overlay,
        active_profile=active_profile,
        collection=collection,
        strict_required=False,
    )

    secret_keys: set[str] = set()
    if manifest and manifest.variables:
        for var in manifest.variables:
            if var.secret:
                secret_keys.add(var.name)
    if collection and hasattr(collection, "variables") and collection.variables:
        for var in collection.variables:
            if var.secret:
                secret_keys.add(var.name)
    if overlay and overlay.secrets:
        secret_keys.update(overlay.secrets.keys())

    detailed: dict[str, ResolvedVariable] = {}
    for name, value in result.variables.items():
        origin = result.provenance.get(name, VariableProvenance.DEFAULT)
        detailed[name] = ResolvedVariable(
            name=name,
            value=value,
            origin=origin,
            is_secret=(name in secret_keys or origin == VariableProvenance.LOCAL_SECRET),
        )

    logger.debug(
        "variable_resolution_detailed_completed total=%d secrets_count=%d",
        len(detailed),
        sum(1 for v in detailed.values() if v.is_secret),
    )

    return detailed
