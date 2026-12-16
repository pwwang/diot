import pytest
from hypothesis import given, settings, strategies as st

from diot import Diot
from diot.transforms import safe_transform, _safe_transform
from diot.utils import DiotFrozenError


@given(st.text(max_size=30))
@settings(max_examples=100, deadline=None)
def test_safe_transform_cache_matches_uncached(s):
    assert safe_transform(s) == _safe_transform(s)
    assert safe_transform(s) == safe_transform(s)
    assert safe_transform(safe_transform(s)) == safe_transform(s)


scalar = st.one_of(st.none(), st.booleans(), st.integers(), st.floats(allow_nan=False), st.text(max_size=5))
values = st.recursive(scalar, lambda c: st.lists(c, max_size=3) | st.dictionaries(st.text(alphabet="abc", min_size=1, max_size=4), c, max_size=3), max_leaves=8)


@given(values)
@settings(max_examples=100, deadline=None)
def test_to_dict_roundtrip(v):
    d = Diot({"x": v})
    out = d.to_dict()
    assert isinstance(out, dict) and out["x"] == v


@pytest.mark.xfail(strict=True, reason=(
    "Diot.pop('a_b') on a Diot({'a-b': 1}, diot_transform='safe') maps the "
    "name to 'a-b' and then deletes keymaps['a-b'] instead of keymaps['a_b'], "
    "raising KeyError even though 'a_b' in d and d.a_b both work."
))
def test_pop_accessible_key_after_transform():
    d = Diot({"a-b": 1}, diot_transform="safe")
    assert d.pop("a_b") == 1


@pytest.mark.xfail(strict=True, reason=(
    "Diot.pop('a-b') removes the entry but leaves the keymap for 'a_b', so "
    "'a_b' in d remains True after the key was popped."
))
def test_contains_false_after_pop_original_key():
    d = Diot({"a-b": 1}, diot_transform="safe")
    assert d.pop("a-b") == 1
    assert "a_b" not in d


@pytest.mark.xfail(strict=True, reason=(
    "Diot inherits content-based dict equality but defines __hash__ = id(self); "
    "Diot(x=1) == Diot(x=1) yet their hashes differ, violating the hash/eq "
    "contract for set members and dict keys."
))
def test_equal_diots_hash_equal():
    a, b = Diot(x=1), Diot(x=1)
    assert a == b
    assert hash(a) == hash(b)


def test_freeze_blocks_mutation_and_unfreeze_restores():
    d = Diot(a=1)
    d.freeze()
    with pytest.raises(DiotFrozenError):
        d.a = 2
    d.unfreeze()
    d.a = 2
    assert d.a == 2
