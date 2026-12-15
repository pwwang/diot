"""Property tests for OrderedDiot ordering, copying and popping invariants."""

from string import ascii_lowercase

import pytest
from hypothesis import assume, given, settings, strategies as st

from diot import OrderedDiot

SETTINGS = dict(max_examples=50, deadline=None, database=None)

ORDER_KEYS = st.text(alphabet=ascii_lowercase, min_size=1, max_size=3).map(
    lambda s: "k" + s
)
INCOMING_KEY = st.from_regex(r"n[a-z]{0,3}", fullmatch=True)
OTHER_KEY = st.from_regex(r"Z[a-z]{0,3}", fullmatch=True)
OTHER_KEY_2 = st.from_regex(r"Y[a-z]{0,3}", fullmatch=True)

VALUE = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(-10, 10),
    st.text(max_size=4),
    st.lists(st.integers(-3, 3), max_size=2),
)

PAIRS = st.lists(
    st.tuples(ORDER_KEYS, VALUE),
    unique_by=lambda kv: kv[0],
    max_size=5,
)
NONEMPTY_PAIRS = st.lists(
    st.tuples(ORDER_KEYS, VALUE),
    unique_by=lambda kv: kv[0],
    min_size=1,
    max_size=5,
)


# ---------------------------------------------------------------------------
# 1. OrderedDiot iteration and copy order (a7c7b7cb)
# ---------------------------------------------------------------------------


@given(
    pairs=NONEMPTY_PAIRS,
    new_key=INCOMING_KEY,
    new_value=VALUE,
)
@settings(**SETTINGS)
def test_ordereddiot_iteration_and_copy_preserve_order(
    pairs, new_key, new_value
):
    keys0 = [key for key, _ in pairs]
    assume(new_key not in keys0)

    od = OrderedDiot(pairs)
    assert list(od.keys()) == keys0
    assert list(od.items()) == pairs
    assert list(od.values()) == [value for _, value in pairs]
    assert list(od) == keys0
    assert list(reversed(od)) == list(reversed(keys0))

    # Inserting at the front changes the logical order while the underlying
    # dict insertion order puts the key at the end.
    od.insert(0, new_key, new_value)
    expected_keys = [new_key] + keys0
    assert list(od.keys()) == expected_keys
    assert list(od) == expected_keys
    assert [key for key, _ in od.items()] == expected_keys
    assert list(od.values()) == [od[key] for key in expected_keys]
    assert od[new_key] == new_value
    assert list(reversed(od)) == list(reversed(expected_keys))

    # Copying preserves both values and logical order (items() is a generator).
    copied = od.copy()
    assert isinstance(copied, OrderedDiot)
    assert list(copied.keys()) == expected_keys
    assert list(copied.items()) == list(od.items())
    assert list(copied) == expected_keys
    assert list(reversed(copied)) == list(reversed(expected_keys))


# ---------------------------------------------------------------------------
# 2. OrderedDiot copy has independent key-order bookkeeping (866dc30b)
# ---------------------------------------------------------------------------


@given(
    pairs=NONEMPTY_PAIRS,
    extra_key=INCOMING_KEY,
    extra_value=VALUE,
    original_key=OTHER_KEY,
    other_extra_key=OTHER_KEY_2,
)
@settings(**SETTINGS)
def test_ordereddiot_copy_has_independent_key_order(
    pairs, extra_key, extra_value, original_key, other_extra_key
):
    keys0 = [key for key, _ in pairs]
    assume(extra_key not in keys0)
    assume(original_key not in keys0)
    assume(other_extra_key not in keys0)

    od = OrderedDiot(pairs)
    copied = od.copy()
    assert list(copied.keys()) == keys0

    # Mutating the copy (add then delete) never leaks into the original order.
    copied[extra_key] = extra_value
    assert list(copied.keys()) == keys0 + [extra_key]
    assert list(od.keys()) == keys0

    victim = keys0[0]
    original_victim_value = od[victim]
    del copied[victim]
    assert list(od.keys()) == keys0
    assert victim in od
    assert od[victim] == original_victim_value
    remaining = keys0[1:]
    assert list(copied.keys()) == remaining + [extra_key]

    # Mutating the original order never leaks into the copy either.
    od[other_extra_key] = extra_value
    assert list(od.keys()) == keys0 + [other_extra_key]
    assert list(copied.keys()) == remaining + [extra_key]


# ---------------------------------------------------------------------------
# 3. OrderedDiot.setdefault registers the key in order (476c9646)
# ---------------------------------------------------------------------------


@given(
    pairs=PAIRS,
    new_key=INCOMING_KEY,
    new_value=VALUE,
    replacement=VALUE,
)
@settings(**SETTINGS)
def test_ordereddiot_setdefault_registers_new_key_in_order(
    pairs, new_key, new_value, replacement
):
    keys0 = [key for key, _ in pairs]
    assume(new_key not in keys0)

    od = OrderedDiot(pairs)
    result = od.setdefault(new_key, new_value)

    assert result == od[new_key]
    assert od[new_key] == new_value
    assert new_key in od
    expected_keys = keys0 + [new_key]
    assert list(od.keys()) == expected_keys
    assert list(od) == expected_keys
    assert list(od.items())[-1] == (new_key, od[new_key])
    assert len(od) == len(keys0) + 1

    # Existing keys keep their value and position; the default is ignored.
    if keys0:
        existing = keys0[0]
        existing_value = od[existing]
        assert od.setdefault(existing, replacement) == existing_value
        assert od[existing] == existing_value
        assert list(od.keys()) == expected_keys


# ---------------------------------------------------------------------------
# 4. OrderedDiot.pop removes or preserves key order (73f8bf28)
# ---------------------------------------------------------------------------


@given(
    pairs=NONEMPTY_PAIRS,
    default=st.one_of(
        st.none(),
        st.integers(-5, 5),
        st.text(max_size=3),
        st.lists(st.integers(-2, 2), max_size=2),
    ),
    missing=INCOMING_KEY,
)
@settings(**SETTINGS)
def test_ordereddiot_pop_removes_or_preserves_order(pairs, default, missing):
    keys0 = [key for key, _ in pairs]
    assume(missing not in keys0)

    od = OrderedDiot(pairs)

    victim = keys0[0]
    victim_value = od[victim]
    assert od.pop(victim) == victim_value
    assert victim not in od
    remaining = keys0[1:]
    assert list(od.keys()) == remaining
    assert list(od.items()) == [(key, od[key]) for key in remaining]

    # Popping a missing key with a default returns the default and leaves the
    # order untouched.
    before_keys = list(od.keys())
    before_contents = dict(od)
    assert od.pop(missing, default) == default
    assert list(od.keys()) == before_keys
    assert dict(od) == before_contents
    assert missing not in od

    # Popping a missing key without a default raises KeyError and leaves the
    # order untouched.
    with pytest.raises(KeyError):
        od.pop(missing)
    assert list(od.keys()) == before_keys
    assert dict(od) == before_contents
