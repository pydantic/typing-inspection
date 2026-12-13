import sys
import typing as t
from enum import Enum
from textwrap import dedent
from typing import Any

import pytest
import typing_extensions as t_e

from typing_inspection import typing_objects
from typing_inspection.introspection import get_literal_values

TypingAlias = t_e.TypeAliasType('TypingAlias', t.Literal[1, 'a'])


@pytest.mark.parametrize(
    ['annotation', 'expected'],
    [
        (t.Literal[1, 'a'], [1, 'a']),
        (t.Literal[1, 'a'], [1, 'a']),
        (t.Literal[1, TypingAlias], [1, TypingAlias]),
    ],
)
def test_literal_values_skip_aliases_no_type_check(annotation: Any, expected: list[Any]) -> None:
    result = get_literal_values(annotation, type_check=False, unpack_type_aliases='skip')
    assert list(result) == expected


def test_literal_values_skip_aliases_type_check() -> None:
    with pytest.raises(TypeError):
        list(get_literal_values(t.Literal[1, TypingAlias], type_check=True, unpack_type_aliases='skip'))


def test_literal_values_type_check() -> None:
    literal = t.Literal[1, True, False, b'', '', None, typing_objects.NoneType]  # noqa: PYI061
    expected = [1, True, False, b'', '', None]
    assert list(get_literal_values(literal, type_check=True, unpack_type_aliases='skip')) == expected
    assert list(get_literal_values(literal, type_check=True, unpack_type_aliases='eager')) == expected

    with pytest.raises(TypeError):
        list(get_literal_values(t.Literal[1.0], type_check=True, unpack_type_aliases='skip'))

    with pytest.raises(TypeError):
        list(get_literal_values(t.Literal[1.0], type_check=True, unpack_type_aliases='eager'))


def test_literal_values_unpack_type_aliases() -> None:
    TestType0 = t_e.TypeAliasType('TestType0', t_e.Literal['a'])
    TestType1 = t_e.TypeAliasType('TestType1', t_e.Literal[TestType0, 'b'])
    TestType2 = t_e.TypeAliasType('TestType2', t.Literal[TestType1, 'c'])

    expected = ['a', 'b', 'c', 'd']

    assert list(get_literal_values(t.Literal[TestType2, 'd'], unpack_type_aliases='eager')) == expected


@pytest.mark.parametrize('unpack_mode', ['eager', 'lenient'])
@pytest.mark.parametrize('type_check', [False, True])
def test_literal_values_unpack_alias_chain(unpack_mode, type_check: bool) -> None:
    Status = t_e.TypeAliasType('Status', t.Literal[1, True, typing_objects.NoneType, 'queued'])
    ExportedStatus = t_e.TypeAliasType('ExportedStatus', Status)
    PublicStatus = t_e.TypeAliasType('PublicStatus', ExportedStatus)
    AllStatus = t_e.TypeAliasType('AllStatus', t.Literal[PublicStatus, 'done', 1, None])  # noqa: PYI061

    result = list(
        get_literal_values(
            t.Literal[AllStatus, ExportedStatus, 'cancelled'],
            type_check=type_check,
            unpack_type_aliases=unpack_mode,
        )
    )
    expected = [1, True, None, 'queued', 'done', 'cancelled']
    assert [(value, type(value)) for value in result] == [(value, type(value)) for value in expected]


def test_literal_values_skip_alias_chain() -> None:
    Status = t_e.TypeAliasType('Status', t.Literal['queued', 'done'])
    ExportedStatus = t_e.TypeAliasType('ExportedStatus', Status)
    literal = t.Literal[ExportedStatus, 'cancelled']

    assert list(get_literal_values(literal, unpack_type_aliases='skip')) == [ExportedStatus, 'cancelled']
    with pytest.raises(TypeError):
        list(get_literal_values(literal, type_check=True, unpack_type_aliases='skip'))


@pytest.mark.parametrize('unpack_mode', ['eager', 'lenient'])
def test_literal_values_alias_chain_type_check(unpack_mode) -> None:
    Invalid = t_e.TypeAliasType('Invalid', t.Literal[1.5])
    ExportedInvalid = t_e.TypeAliasType('ExportedInvalid', Invalid)

    assert list(get_literal_values(t.Literal[ExportedInvalid], unpack_type_aliases=unpack_mode)) == [1.5]
    with pytest.raises(TypeError, match=r'1\.5 is not a valid literal value'):
        list(get_literal_values(t.Literal[ExportedInvalid], type_check=True, unpack_type_aliases=unpack_mode))


@pytest.mark.skipif(sys.version_info < (3, 12), reason='Requires new `type` statement syntax.')
@pytest.mark.parametrize('unpack_mode', ['eager', 'lenient', 'skip'])
def test_literal_values_native_alias_chain(create_module, unpack_mode) -> None:
    module = create_module(
        dedent("""
    from typing import Literal

    type Status = Literal['queued', 'done']
    type ExportedStatus = Status
    type PublicStatus = ExportedStatus
    """)
    )

    expected = [module.PublicStatus, 'cancelled'] if unpack_mode == 'skip' else ['queued', 'done', 'cancelled']
    assert (
        list(get_literal_values(t.Literal[module.PublicStatus, 'cancelled'], unpack_type_aliases=unpack_mode))
        == expected
    )


@pytest.mark.skipif(sys.version_info < (3, 12), reason='Requires new `type` statement syntax.')
def test_literal_values_alias_chain_undefined(create_module) -> None:
    module = create_module(
        dedent("""
    from typing import Literal

    type Status = Undefined
    type ExportedStatus = Status
    type AllStatus = Literal['queued', ExportedStatus]
    """)
    )
    literal = t.Literal[module.AllStatus, 'cancelled']

    assert list(get_literal_values(literal, unpack_type_aliases='lenient')) == [
        'queued',
        module.ExportedStatus,
        'cancelled',
    ]
    with pytest.raises(NameError, match='Undefined'):
        list(get_literal_values(literal, unpack_type_aliases='eager'))
    with pytest.raises(TypeError):
        list(get_literal_values(literal, type_check=True, unpack_type_aliases='lenient'))

    module.Undefined = t.Literal['done']
    assert list(get_literal_values(literal)) == ['queued', 'done', 'cancelled']


@pytest.mark.skipif(sys.version_info < (3, 12), reason='Requires new `type` statement syntax.')
def test_literal_values_unpack_type_aliases_undefined(create_module) -> None:
    code = dedent("""
    from typing import Literal

    type TestType0 = Literal[Undefined, 'a']
    type TestType1 = Literal[TestType0, 'b']
    """)

    module = create_module(code)
    expected = [module.TestType0, 'b', 'c']

    assert list(get_literal_values(t.Literal[module.TestType1, 'c'], unpack_type_aliases='lenient')) == expected

    with pytest.raises(NameError):
        list(get_literal_values(t.Literal[module.TestType1, 'c'], unpack_type_aliases='eager'))

    with pytest.raises(TypeError):
        # As `TestType0` can't be unpacked, it isn't a valid literal value:
        list(get_literal_values(t.Literal[module.TestType1, 'c'], type_check=True, unpack_type_aliases='lenient'))


def test_literal_values_unhashable_type() -> None:
    assert list(get_literal_values(t_e.Literal[[1, 'a']])) == [[1, 'a']]


@pytest.mark.parametrize('unpack_mode', ['eager', 'lenient'])
@pytest.mark.parametrize('type_check', [False, True])
def test_literal_values_none_type_alias(unpack_mode: t.Literal['eager', 'lenient'], type_check: bool) -> None:
    NoneAlias = t_e.TypeAliasType('NoneAlias', None)
    NoneTypeAlias = t_e.TypeAliasType('NoneTypeAlias', typing_objects.NoneType)
    ChainedNone = t_e.TypeAliasType('ChainedNone', NoneAlias)
    AnnotatedNone = t_e.TypeAliasType('AnnotatedNone', t.Annotated[None, 'meta'])

    result = list(
        get_literal_values(
            t.Literal[
                NoneAlias,
                NoneTypeAlias,
                ChainedNone,
                AnnotatedNone,
                None,  # noqa: PYI061
                typing_objects.NoneType,
                0,
                False,
                1,
                True,
            ],
            type_check=type_check,
            unpack_type_aliases=unpack_mode,
        )
    )
    assert [(v, type(v)) for v in result] == [
        (None, typing_objects.NoneType),
        (0, int),
        (False, bool),
        (1, int),
        (True, bool),
    ]

    assert list(get_literal_values(t.Literal[NoneAlias, 1], unpack_type_aliases='skip')) == [NoneAlias, 1]
    with pytest.raises(TypeError, match=r'NoneAlias is not a valid literal value'):
        list(get_literal_values(t.Literal[NoneAlias, 1], type_check=True, unpack_type_aliases='skip'))

    class UnhashableEnum(Enum):
        __hash__ = None  # pyright: ignore[reportAssignmentType]
        x = 'x'

    LitNoneDup = t_e.TypeAliasType('LitNoneDup', t.Literal[None, typing_objects.NoneType])  # noqa: PYI061
    assert list(
        get_literal_values(
            t.Literal[LitNoneDup, UnhashableEnum.x],
            type_check=type_check,
            unpack_type_aliases=unpack_mode,
        )
    ) == [None, UnhashableEnum.x]

    OverlapA = t_e.TypeAliasType('OverlapA', t.Literal[1, 2])
    OverlapB = t_e.TypeAliasType('OverlapB', t.Literal[2, 3])
    OverlapUnion = t_e.TypeAliasType('OverlapUnion', OverlapA | OverlapB)
    assert list(
        get_literal_values(
            t.Literal[OverlapUnion, UnhashableEnum.x],
            type_check=type_check,
            unpack_type_aliases=unpack_mode,
        )
    ) == [1, 2, 3, UnhashableEnum.x]


@pytest.mark.parametrize('unpack_mode', ['eager', 'lenient'])
@pytest.mark.parametrize('type_check', [False, True])
def test_literal_values_union_and_annotated_type_aliases(
    unpack_mode: t.Literal['eager', 'lenient'], type_check: bool
) -> None:
    A = t_e.TypeAliasType('A', t.Literal[1])
    B = t_e.TypeAliasType('B', t.Literal[2])
    UnionOfAliases = t_e.TypeAliasType('UnionOfAliases', A | B)
    TypingUnionOfAliases = t_e.TypeAliasType('TypingUnionOfAliases', t.Union[A, B])  # noqa: UP007
    UnionOfLiterals = t_e.TypeAliasType('UnionOfLiterals', t.Literal[1] | t.Literal[2])  # noqa: PYI030
    OptionalAlias = t_e.TypeAliasType('OptionalAlias', A | None)
    AnnotatedAlias = t_e.TypeAliasType('AnnotatedAlias', t.Annotated[A, 'meta'])
    AnnotatedLiteral = t_e.TypeAliasType('AnnotatedLiteral', t.Annotated[t.Literal[1], 'meta'])
    AnnotatedUnion = t_e.TypeAliasType('AnnotatedUnion', t.Annotated[A | B, 'meta'])
    UnionOfAnnotated = t_e.TypeAliasType(
        'UnionOfAnnotated', t.Annotated[A, 'm1'] | t.Annotated[t.Literal[True], 'm2'] | None
    )

    assert list(
        get_literal_values(t.Literal[UnionOfAliases], type_check=type_check, unpack_type_aliases=unpack_mode)
    ) == [1, 2]
    assert list(
        get_literal_values(t.Literal[TypingUnionOfAliases], type_check=type_check, unpack_type_aliases=unpack_mode)
    ) == [1, 2]
    assert list(
        get_literal_values(t.Literal[UnionOfLiterals], type_check=type_check, unpack_type_aliases=unpack_mode)
    ) == [1, 2]
    assert list(
        get_literal_values(t.Literal[OptionalAlias], type_check=type_check, unpack_type_aliases=unpack_mode)
    ) == [1, None]
    assert list(
        get_literal_values(t.Literal[AnnotatedAlias], type_check=type_check, unpack_type_aliases=unpack_mode)
    ) == [1]
    assert list(
        get_literal_values(t.Literal[AnnotatedLiteral], type_check=type_check, unpack_type_aliases=unpack_mode)
    ) == [1]
    assert list(
        get_literal_values(t.Literal[AnnotatedUnion], type_check=type_check, unpack_type_aliases=unpack_mode)
    ) == [1, 2]
    combined = list(
        get_literal_values(t.Literal[UnionOfAnnotated], type_check=type_check, unpack_type_aliases=unpack_mode)
    )
    assert [(v, type(v)) for v in combined] == [(1, int), (True, bool), (None, typing_objects.NoneType)]


class _FakeArgsObj:
    __args__ = (1, 2)


_LitA = t_e.TypeAliasType('_LitA', t.Literal[1])
_BadIntAlias = t_e.TypeAliasType('_BadIntAlias', int)


@pytest.mark.parametrize('unpack_mode', ['eager', 'lenient'])
@pytest.mark.parametrize(
    'alias_target',
    [
        int,
        list[int],
        tuple[1, 2],  # pyright: ignore[reportInvalidTypeArguments]
        t.Annotated[int, 'meta'],
        t.Annotated[_BadIntAlias, 'meta'],
        t.Annotated['a', 'meta'],  # noqa: F821
        _LitA | int,
        int | _LitA,
        _LitA | _BadIntAlias,
        t.Literal[1] | int,  # noqa: PYI051
        t.Literal,
        'a',
        1,
        _FakeArgsObj(),
    ],
    ids=[
        'int',
        'list-generic',
        'tuple-of-literals',
        'annotated-int',
        'annotated-bad-alias',
        'annotated-str',
        'alias-union-int',
        'int-union-alias',
        'alias-union-bad-alias',
        'literal-union-int',
        'bare-literal',
        'str-value',
        'int-value',
        'custom-args-obj',
    ],
)
def test_literal_values_non_literal_type_alias(unpack_mode: t.Literal['eager', 'lenient'], alias_target: Any) -> None:
    BadAlias = t_e.TypeAliasType('BadAlias', alias_target)
    ChainedBad = t_e.TypeAliasType('ChainedBad', BadAlias)
    NestedBad = t_e.TypeAliasType('NestedBad', t.Literal[ChainedBad, 'ok'])

    assert list(get_literal_values(t.Literal[BadAlias, 'ok'], type_check=False, unpack_type_aliases=unpack_mode)) == [
        BadAlias,
        'ok',
    ]
    assert list(get_literal_values(t.Literal[NestedBad], type_check=False, unpack_type_aliases=unpack_mode)) == [
        ChainedBad,
        'ok',
    ]
    assert list(get_literal_values(t_e.Literal[[1], BadAlias], type_check=False, unpack_type_aliases=unpack_mode)) == [
        [1],
        BadAlias,
    ]

    with pytest.raises(TypeError, match=r'BadAlias is not a valid literal value'):
        list(get_literal_values(t.Literal[BadAlias], type_check=True, unpack_type_aliases=unpack_mode))
    with pytest.raises(TypeError, match=r'ChainedBad is not a valid literal value'):
        list(get_literal_values(t.Literal[NestedBad], type_check=True, unpack_type_aliases=unpack_mode))
    with pytest.raises(TypeError, match=r'BadAlias is not a valid literal value'):
        list(get_literal_values(t.Literal[BadAlias], type_check=True, unpack_type_aliases='skip'))


@pytest.mark.skipif(sys.version_info < (3, 12), reason='Requires new `type` statement syntax.')
@pytest.mark.parametrize('unpack_mode', ['eager', 'lenient'])
def test_literal_values_native_non_literal_alias(create_module, unpack_mode: t.Literal['eager', 'lenient']) -> None:
    module = create_module(
        dedent("""
    from typing import Annotated, Literal

    type A = Literal[1]
    type B = Literal[2]
    type U = A | B
    type M = A | None
    type T = Annotated[A, 'meta']
    type NoneAlias = None
    type BadInt = int
    type BadTuple = tuple[1, 2]
    type BadUnion = A | int
    type BadAnnotated = Annotated[int, 'meta']
    type NestedBad = Literal[BadInt, 'ok']
    type Undef = MissingName
    type UnionWithUndef = A | Undef
    type AnnotatedUndef = Annotated[Undef, 'meta']
    type BadUnionWithUndef = Undef | int
    type IntThenUndef = int | Undef
    type IntThenLiteralUndef = int | Literal[Undef]
    type UnionLiteralBad = Literal[BadInt] | Literal[1]
    type DiamondB = A | Literal[2]
    type DiamondC = A | Literal[3]
    type Diamond = DiamondB | DiamondC
    type DirectCycle = DirectCycle
    type MutualA = MutualB
    type MutualB = MutualA
    type AnnotatedCycleUnion = Annotated[AnnotatedCycleUnion, 'm'] | int
    type LiteralCycle = Literal[LiteralCycle]
    type LiteralUnionCycle = Literal[1] | LiteralUnionCycle
    type CycleThenUndef = Annotated[CycleThenUndef, 'm'] | Undef
    """)
    )

    assert list(
        get_literal_values(
            t.Literal[module.NoneAlias, None, 1],  # noqa: PYI061
            type_check=True,
            unpack_type_aliases=unpack_mode,
        )
    ) == [None, 1]
    assert list(get_literal_values(t.Literal[module.U], type_check=True, unpack_type_aliases=unpack_mode)) == [1, 2]
    assert list(get_literal_values(t.Literal[module.M], type_check=True, unpack_type_aliases=unpack_mode)) == [1, None]
    assert list(get_literal_values(t.Literal[module.T], type_check=True, unpack_type_aliases=unpack_mode)) == [1]
    assert list(get_literal_values(t.Literal[module.Diamond], type_check=True, unpack_type_aliases=unpack_mode)) == [
        1,
        2,
        3,
    ]
    assert list(
        get_literal_values(t.Literal[module.UnionLiteralBad], type_check=False, unpack_type_aliases=unpack_mode)
    ) == [module.BadInt, 1]
    with pytest.raises(TypeError, match=r'BadInt is not a valid literal value'):
        list(get_literal_values(t.Literal[module.UnionLiteralBad], type_check=True, unpack_type_aliases=unpack_mode))

    for bad_alias in (
        module.BadInt,
        module.BadTuple,
        module.BadUnion,
        module.BadAnnotated,
        module.DirectCycle,
        module.MutualA,
        module.AnnotatedCycleUnion,
        module.LiteralCycle,
        module.LiteralUnionCycle,
    ):
        assert list(get_literal_values(t.Literal[bad_alias, 1], type_check=False, unpack_type_aliases=unpack_mode)) == [
            bad_alias,
            1,
        ]
        with pytest.raises(TypeError, match=rf'{bad_alias.__name__} is not a valid literal value'):
            list(get_literal_values(t.Literal[bad_alias], type_check=True, unpack_type_aliases=unpack_mode))

    assert list(get_literal_values(t.Literal[module.NestedBad], type_check=False, unpack_type_aliases=unpack_mode)) == [
        module.BadInt,
        'ok',
    ]
    with pytest.raises(TypeError, match=r'BadInt is not a valid literal value'):
        list(get_literal_values(t.Literal[module.NestedBad], type_check=True, unpack_type_aliases=unpack_mode))

    if unpack_mode == 'eager':
        for undef_alias in (
            module.UnionWithUndef,
            module.AnnotatedUndef,
            module.BadUnionWithUndef,
            module.IntThenUndef,
            module.IntThenLiteralUndef,
            module.CycleThenUndef,
        ):
            with pytest.raises(NameError):
                list(get_literal_values(t.Literal[undef_alias], unpack_type_aliases='eager'))
            with pytest.raises(NameError):
                list(get_literal_values(t.Literal[undef_alias], type_check=True, unpack_type_aliases='eager'))
    else:
        assert list(get_literal_values(t.Literal[module.UnionWithUndef], unpack_type_aliases='lenient')) == [
            1,
            module.Undef,
        ]
        assert list(get_literal_values(t.Literal[module.AnnotatedUndef], unpack_type_aliases='lenient')) == [
            module.Undef
        ]
        assert list(get_literal_values(t.Literal[module.BadUnionWithUndef], unpack_type_aliases='lenient')) == [
            module.BadUnionWithUndef
        ]
        assert list(get_literal_values(t.Literal[module.IntThenUndef], unpack_type_aliases='lenient')) == [
            module.IntThenUndef
        ]
        assert list(get_literal_values(t.Literal[module.CycleThenUndef], unpack_type_aliases='lenient')) == [
            module.CycleThenUndef
        ]
        with pytest.raises(TypeError, match=r'Undef is not a valid literal value'):
            list(get_literal_values(t.Literal[module.UnionWithUndef], type_check=True, unpack_type_aliases='lenient'))
        with pytest.raises(TypeError, match=r'Undef is not a valid literal value'):
            list(get_literal_values(t.Literal[module.AnnotatedUndef], type_check=True, unpack_type_aliases='lenient'))
        with pytest.raises(TypeError, match=r'Undef is not a valid literal value'):
            list(
                get_literal_values(t.Literal[module.BadUnionWithUndef], type_check=True, unpack_type_aliases='lenient')
            )
        with pytest.raises(TypeError, match=r'IntThenUndef is not a valid literal value'):
            list(get_literal_values(t.Literal[module.IntThenUndef], type_check=True, unpack_type_aliases='lenient'))
        with pytest.raises(TypeError, match=r'CycleThenUndef is not a valid literal value'):
            list(get_literal_values(t.Literal[module.CycleThenUndef], type_check=True, unpack_type_aliases='lenient'))


@pytest.mark.skipif(
    sys.version_info >= (3, 13, 15),
    reason='Unashable arguments are deduplicated (https://github.com/python/cpython/pull/153914)',
)
def test_duplicate_literal_values_unhashable_type() -> None:
    assert list(get_literal_values(t_e.Literal[[1, 'a'], [1, 'a']])) == [[1, 'a'], [1, 'a']]  # noqa: PYI062
