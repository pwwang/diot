"""Property tests for Diot invariants restored by historical bug fixes."""

from copy import deepcopy
from string import ascii_lowercase

import pytest
from hypothesis import assume, example, given, settings, strategies as st

from diot import Diot, OrderedDiot

SETTINGS = dict(max_examples=50, deadline=None, database=None)

IDENTITY_KEYS = st.text(alphabet=ascii_lowercase, min_size=1, max_size=4)

LEAF = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(-100, 100),
    st.floats(allow_nan=False, allow_infinity=False),
    st.text(max_size=6),
)

NESTED = st.recursive(
    LEAF,
    lambda children: st.one_of(
        st.lists(children, max_size=3),
        st.dictionaries(IDENTITY_KEYS, children, max_size=3),
    ),
    max_leaves=8,
)


@st.composite
def rich_pairs(draw, max_size=4, allow_empty=True):
    """Key-value pairs whose transformed keys are always distinct.

    The first key may be the empty string; other keys carry an indexed prefix
    so unicode/dash/space keys cannot collide after safe transformation.
    """
    size = draw(st.integers(0, max_size))
    pairs = []
    for i in range(size):
        if allow_empty and i == 0 and draw(st.booleans()):
            key = ""
        else:
            raw = draw(
                st.one_of(
                    st.just("a-b"),
                    st.just("键值"),
                    st.just("with space"),
                    st.text(max_size=4),
                )
            )
            key = f"k{i}_{raw}"
        pairs.append((key, draw(NESTED)))
    return pairs


# ---------------------------------------------------------------------------
# 1. Hashability (b36904c)
# ---------------------------------------------------------------------------


@given(pairs=rich_pairs())
@settings(**SETTINGS)
def test_hash_identity_contract(pairs):
    data = dict(pairs)
    d1 = Diot(data)
    d2 = Diot(data)

    h = hash(d1)
    assert isinstance(h, int)
    assert hash(d1) == h
    assert hash(d2) == hash(d2)
    assert hash(d1) != hash(d2)

    members = {d1, d2}
    assert len(members) == 2
    assert d1 in members and d2 in members

    lookup = {d1: "first", d2: "second"}
    assert lookup[d1] == "first"
    assert lookup[d2] == "second"

    # Identity hashing survives mutation and keeps set/dict membership.
    d1["added_after_hashing"] = 123
    assert hash(d1) == h
    assert d1 in members and d2 in members
    assert lookup[d1] == "first"

    # Subclasses inherit identity hashing too.
    from diot import CamelDiot, FrozenDiot, SnakeDiot

    subclasses = [
        CamelDiot(a_b=1),
        SnakeDiot(aB=1),
        OrderedDiot([("x", 1)]),
        FrozenDiot(a=1),
    ]
    for obj in subclasses:
        assert isinstance(hash(obj), int)
        assert len({obj, obj}) == 1
        assert obj in {obj}


# ---------------------------------------------------------------------------
# 2. Missing key handlers (853e050f, e49a81aa, 5b8b3886)
# ---------------------------------------------------------------------------


MISSING_DATA_KEYS = st.from_regex(r"z[a-z]{0,3}", fullmatch=True)
MISSING_QUERY = st.from_regex(r"q[a-z]{0,3}", fullmatch=True)


def _data_dict(pairs):
    return dict(pairs)


@given(
    pairs=rich_pairs(max_size=3),
    missing=MISSING_QUERY,
)
@settings(**SETTINGS)
def test_missing_handler_callable_and_default_errors(pairs, missing):
    data = {k: v for k, v in pairs if not k.startswith("q")}
    assume(missing not in data)
    calls = []

    def handler(key, diot):
        calls.append((key, diot))
        return ("handled", key, len(diot))

    d = Diot(data, diot_missing=handler)
    assert "diot_missing" not in d
    assert len(d) == len(data)

    expected = ("handled", missing, len(data))
    assert d[missing] == expected
    assert getattr(d, missing) == expected
    assert len(calls) == 2
    assert all(key == missing and obj is d for key, obj in calls)
    assert missing not in d
    assert len(d) == len(data)

    # The default handler still raises KeyError by item and AttributeError by
    # attribute.
    plain = Diot(data)
    with pytest.raises(KeyError):
        _ = plain[missing]
    with pytest.raises(AttributeError):
        getattr(plain, missing)


MISSING_LITERAL = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(-10, 10),
    st.text(max_size=5),
    st.lists(st.integers(-5, 5), max_size=3),
    st.dictionaries(
        st.from_regex(r"m[a-z]{0,2}", fullmatch=True),
        st.integers(-5, 5),
        max_size=2,
    ),
)


@given(pairs=rich_pairs(max_size=3), default=MISSING_LITERAL, missing=MISSING_QUERY)
@example(pairs=[], default=0, missing="qmissing")
@example(pairs=[], default=False, missing="qmissing")
@settings(**SETTINGS)
def test_missing_handler_literal_defaults(pairs, default, missing):
    data = {k: v for k, v in pairs if not k.startswith("q")}
    assume(missing not in data)

    d = Diot(data, diot_missing=default)
    assert "diot_missing" not in d
    assert len(d) == len(data)

    assert d[missing] == default
    assert getattr(d, missing) == default
    assert d[missing] is default
    assert getattr(d, missing) is default
    assert missing not in d
    assert len(d) == len(data)


class MissingBoom(Exception):
    pass


@given(
    pairs=rich_pairs(max_size=3),
    missing=MISSING_QUERY,
    kind=st.sampled_from(["exception_class", "exception_instance", "callable"]),
    message=st.text(max_size=8),
)
@settings(**SETTINGS)
def test_missing_handler_exception_propagates_to_attribute(
    pairs, missing, kind, message
):
    data = {k: v for k, v in pairs if not k.startswith("q")}
    assume(missing not in data)

    if kind == "exception_class":
        d = Diot(data, diot_missing=RuntimeError)
        expected_type = RuntimeError
    elif kind == "exception_instance":
        exc = MissingBoom(message)
        d = Diot(data, diot_missing=exc)
        expected_type = MissingBoom
    else:

        def raiser(key, diot):
            raise MissingBoom(message)

        d = Diot(data, diot_missing=raiser)
        expected_type = MissingBoom

    with pytest.raises(expected_type) as item_exc:
        _ = d[missing]
    with pytest.raises(expected_type) as attr_exc:
        getattr(d, missing)

    assert type(item_exc.value) is expected_type
    assert type(attr_exc.value) is expected_type
    if kind != "exception_class":
        assert str(item_exc.value) == message
        assert str(attr_exc.value) == message
    else:
        assert str(item_exc.value) == str(attr_exc.value)
    assert missing not in d


# ---------------------------------------------------------------------------
# 3. deepcopy metadata (d7eef336)
# ---------------------------------------------------------------------------


DEEP_TRANSFORMS = st.sampled_from(
    ["safe", "camel_case", "snake_case", "upper", "lower"]
)
DEEP_NEST = st.sampled_from(
    [True, False, [dict], [dict, list], [list], [dict, list, tuple]]
)
DEEP_MISSING = st.one_of(
    st.sampled_from([None, 0, False, "fallback"]),
    st.lists(st.integers(-3, 3), max_size=3),
    st.dictionaries(
        st.from_regex(r"m[a-z]{0,2}", fullmatch=True),
        st.integers(-3, 3),
        max_size=2,
    ),
)


@given(
    pairs=rich_pairs(max_size=3, allow_empty=False),
    transform=DEEP_TRANSFORMS,
    nest_types=DEEP_NEST,
    missing=DEEP_MISSING,
)
@settings(**SETTINGS)
def test_deepcopy_preserves_config_and_is_independent(
    pairs, transform, nest_types, missing
):
    data = dict(pairs)
    d = Diot(
        data,
        diot_nest=nest_types,
        diot_transform=transform,
        diot_missing=missing,
    )
    copied = deepcopy(d)

    assert copied is not d
    assert type(copied) is type(d)
    assert copied == d
    assert list(copied.accessible_keys()) == list(d.accessible_keys())
    assert copied.__diot__["keymaps"] == d.__diot__["keymaps"]
    assert copied.__diot__["keymaps"] is not d.__diot__["keymaps"]
    assert copied.__diot__["nest"] == d.__diot__["nest"]
    assert copied.__diot__["transform"] is d.__diot__["transform"]

    # Missing handler configuration is preserved for both access styles.
    assert copied["zz_missing"] == missing
    assert getattr(copied, "zz_missing") == missing
    assert d["zz_missing"] == missing

    # Mutable metadata is deep-copied rather than shared.
    if isinstance(missing, (list, dict)):
        original_missing = deepcopy(missing)
        copy_missing = copied["zz_missing"]
        assert copy_missing is not d["zz_missing"]
        if isinstance(copy_missing, list):
            copy_missing.append("mutated")
        else:
            copy_missing["mutated"] = 1
        assert d["zz_missing"] == original_missing
        if isinstance(nest_types, list):
            assert copied.__diot__["nest"] is not d.__diot__["nest"]
            copied.__diot__["nest"].append(set)
            assert set not in d.__diot__["nest"]

    # Changing the copy does not change the original or nested values.
    copied["zz_added"] = 1
    assert "zz_added" not in d
    assert len(copied) == len(d) + 1
    for key, value in d.items():
        if isinstance(value, Diot):
            copied_value = copied[key]
            assert copied_value is not value
            copied_value["zz_nested_added"] = 2
            assert "zz_nested_added" not in value
            break


# ---------------------------------------------------------------------------
# 4. update_recursively merges all depths (1e7caf1c)
# ---------------------------------------------------------------------------

MERGE_KEYS = st.sampled_from(["a", "b", "c"])
MERGE_LEAF = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(-9, 9),
    st.text(max_size=3),
    st.lists(st.integers(-3, 3), max_size=2),
)


@st.composite
def nested_base(draw, depth):
    if depth == 0:
        return draw(MERGE_LEAF)
    return draw(
        st.dictionaries(
            MERGE_KEYS,
            nested_base(depth - 1),
            min_size=2,
            max_size=2,
        )
    )


@st.composite
def merge_pair(draw):
    base = draw(nested_base(3))

    def make_update(node, depth):
        if not isinstance(node, dict):
            return draw(MERGE_LEAF)
        keys = list(node.keys())
        chosen = {}
        dict_keys = [k for k in keys if isinstance(node[k], dict)]
        if dict_keys and depth >= 2:
            first = draw(st.sampled_from(dict_keys))
            chosen[first] = make_update(node[first], depth - 1)
        for k in keys:
            if k in chosen:
                continue
            action = draw(st.sampled_from(["skip", "leaf", "recurse"]))
            value = node[k]
            if action == "skip":
                continue
            if action == "leaf" or not isinstance(value, dict):
                chosen[k] = draw(MERGE_LEAF)
            else:
                chosen[k] = make_update(value, depth - 1)
        if not chosen:
            k = draw(st.sampled_from(keys))
            value = node[k]
            chosen[k] = (
                make_update(value, depth - 1)
                if isinstance(value, dict)
                else draw(MERGE_LEAF)
            )
        # At the deepest dict level, make sure at least one sibling is omitted
        # from the update so recursive merging must preserve it.
        if depth == 1 and len(keys) > 1:
            if len(chosen) == len(keys):
                del chosen[draw(st.sampled_from(keys))]
            if not chosen:
                chosen[draw(st.sampled_from(keys))] = draw(MERGE_LEAF)
        if draw(st.booleans()):
            new_key = draw(MERGE_KEYS)
            if new_key not in node:
                chosen[new_key] = draw(
                    st.one_of(MERGE_LEAF, nested_base(1))
                )
        return chosen

    update = make_update(base, 3)
    return base, update


def _reference_merge(base, update):
    out = deepcopy(base)
    for key, value in update.items():
        if (
            key in out
            and isinstance(out[key], dict)
            and isinstance(value, dict)
        ):
            out[key] = _reference_merge(out[key], value)
        else:
            out[key] = deepcopy(value)
    return out


@given(pair=merge_pair())
@settings(**SETTINGS)
def test_update_recursively_merges_all_nested_levels(pair):
    base, update = pair
    update_snapshot = deepcopy(update)
    expected = _reference_merge(base, update)

    d = Diot(base, diot_nest=True)
    d.update_recursively(update)

    assert d == expected
    assert update == update_snapshot

    # Every mapping surviving in the result is nested as a Diot.
    def check_nested(node, actual):
        for key, value in node.items():
            if isinstance(value, dict):
                assert isinstance(actual[key], Diot)
                check_nested(value, actual[key])
            else:
                assert actual[key] == value

    check_nested(expected, d)


# ---------------------------------------------------------------------------
# 5. Transform alias assignment with the same object (39529085)
# ---------------------------------------------------------------------------

SEPARATORS = st.sampled_from([" ", "-", "/", ",", "@", "+", ":", "|"])
SMALL_LEAF = st.one_of(st.integers(-5, 5), st.text(max_size=4), st.booleans(), st.none())


@given(
    sep_original=SEPARATORS,
    sep_alias=SEPARATORS,
    value=st.lists(SMALL_LEAF, max_size=3),
    fresh=st.lists(SMALL_LEAF, max_size=3),
)
@settings(**SETTINGS)
def test_transform_alias_same_object_assignment(
    sep_original, sep_alias, value, fresh
):
    assume(sep_original != sep_alias)
    original_key = f"a{sep_original}b"
    alias_key = f"a{sep_alias}b"
    accessible = "a_b"

    d = Diot({original_key: value})
    assert list(d.accessible_keys()) == [accessible]
    stored = d[accessible]

    # Assigning the identical object under the colliding alias must not raise;
    # all access paths still yield the same value and the original key stays.
    d[alias_key] = stored
    assert d[accessible] == stored
    assert d[alias_key] == stored
    assert d[original_key] == stored
    assert getattr(d, accessible) == stored

    # A distinct (even equal) object under the colliding alias is rejected and
    # leaves the mapping and keymaps untouched.
    d2 = Diot({original_key: value})
    before_contents = dict(d2)
    before_keymaps = dict(d2.__diot__["keymaps"])
    stored2 = d2[accessible]
    different = fresh
    if different is stored2:
        different = [*fresh, "different"]
    assert different is not stored2
    with pytest.raises(KeyError):
        d2[alias_key] = different
    assert dict(d2) == before_contents
    assert dict(d2.__diot__["keymaps"]) == before_keymaps


# ---------------------------------------------------------------------------
# 6. nest preserves list/tuple subclass types (476c9646)
# ---------------------------------------------------------------------------


class CustomList(list):
    pass


class CustomTuple(tuple):
    pass


NEST_OPTIONS = st.sampled_from(
    [True, [dict, list, tuple], [list, tuple, dict], [list]]
)


@given(
    items=st.lists(
        st.one_of(
            st.integers(-5, 5),
            st.text(max_size=3),
            st.dictionaries(IDENTITY_KEYS, st.integers(-5, 5), max_size=2),
            st.lists(st.integers(-3, 3), max_size=2),
        ),
        max_size=4,
    ),
    nest_types=NEST_OPTIONS,
)
@settings(**SETTINGS)
def test_nest_preserves_sequence_subclass_types(items, nest_types):
    inner = CustomTuple(items)
    value = CustomList([*items, inner])
    d = Diot({"seq": value}, diot_nest=nest_types)

    out = d["seq"]
    assert out == value
    assert type(out) is CustomList
    assert type(out[-1]) is CustomTuple
    assert isinstance(out[-1], CustomTuple)

    normalized = (
        [dict, list, tuple]
        if nest_types is True
        else list(nest_types)
    )
    if dict in normalized:
        for i, item in enumerate(items):
            if isinstance(item, dict):
                assert isinstance(out[i], Diot)
                assert out[i] == item


# ---------------------------------------------------------------------------
# 7. Missing rtoml ImportError message names rtoml (fde37f5b)
# ---------------------------------------------------------------------------


def test_missing_rtoml_import_error_names_package(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "rtoml", None)
    d = Diot(a=1)
    with pytest.raises(ImportError) as excinfo:
        d.to_toml()
    message = str(excinfo.value)
    assert "rtoml" in message
    assert "toml" in message.lower()

    with pytest.raises(ImportError) as excinfo_file:
        d.to_toml("unused.toml")
    assert "rtoml" in str(excinfo_file.value)
