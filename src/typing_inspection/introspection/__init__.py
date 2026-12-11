"""High-level introspection utilities, used to inspect type annotations."""

from __future__ import annotations

from ._annotation_inspection import (
    UNKNOWN,
    AnnotationSource,
    ForbiddenQualifier,
    InspectedAnnotation,
    Qualifier,
    inspect_annotation,
)
from ._literals import get_literal_values
from ._unions import is_union_origin

__all__ = (
    'UNKNOWN',
    'AnnotationSource',
    'ForbiddenQualifier',
    'InspectedAnnotation',
    'Qualifier',
    'get_literal_values',
    'inspect_annotation',
    'is_union_origin',
)
