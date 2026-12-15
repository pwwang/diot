# Implicit invariants — `diot`

Scope: `diot` dot-accessible mapping, key transforms and serialization. Diot values are used as config objects throughout pipen and simpleconf; transform cache and hash semantics are flagged for optimization.

Status legend: **proven** = step-by-step argument from cited lines (plus tests where noted); **argued-only** = argued from cited lines and/or a bounded hypothesis search, not a proof; **counterexample found** = minimized failing case saved as an `xfail` test in `tests/test_invariants.py`; **unverified** = not established.

| ID | Invariant | Location | Status | Opt-relevant | Evidence |
|----|-----------|----------|--------|--------------|----------|
| INV-1 | `Diot.pop(name)` must find a key by its accessible/transformed name and keep the keymap consistent | `diot/diot.py:303-324` | counterexample found | YES — stale keymap/containment affects config merges and any cache keyed on Diot lookups | Argument: for `Diot({'a-b': 1}, diot_transform='safe')`, `keymaps={'a_b': 'a-b'}` (`__init__` 193-202). `pop('a_b')`: line 319 maps `name` to `'a-b'`, then line 321 does `del keymaps['a-b']` (the mapped key instead of the keymap key `'a_b'`) → raises `KeyError('a-b')`. `pop('a-b')` (line 319 false) removes the dict entry but leaves `keymaps['a_b']='a-b'`; afterwards `'a_b' in d` is True (561-564). Minimized `xfail` tests: `test_pop_accessible_key_after_transform`, `test_contains_false_after_pop_original_key`. |
| INV-2 | Equal `Diot` objects must have equal hashes (Python hash/eq contract) when used as set elements / dict keys | `diot/diot.py:459-464` | counterexample found | YES — any cache keyed by Diot values will miss for equal-but-distinct keys | Argument: `Diot` inherits content-based `dict.__eq__` but defines `__hash__ = id(self)` (459-464). `Diot(x=1) == Diot(x=1)` is True while `hash()` values differ; `{a, b}` has length 2 and `{a:1}[b]` misses. Minimized `xfail` test: `test_equal_diots_hash_equal`. The comment calls identity hashing 'the only safe choice' — that is a design trade-off (mutable mappings should normally be unhashable), recorded here as a design question. |
| INV-3 | `safe_transform` is a pure deterministic function of `(type(item), item)`; the memo `_SAFE_CACHE` never changes its result | `diot/transforms.py:15-47, 50-62` | proven | YES — a global memo cache; key completeness matters | Argument: only exact `str`/`bytes` are cached (35); key is `(type(item), item)` (38); on miss it computes `_safe_transform(item)` (43) and stores it (46). The only other state change is `clear()` when full (44-45), which converts hits to misses but returns the same recomputed value. Passing hypothesis test `tests/test_invariants.py::test_safe_transform_cache_matches_uncached` (100 examples) also checks idempotence `safe_transform(safe_transform(s)) == safe_transform(s)`. |
| INV-4 | For `str`/`bytes` keys, `safe_transform` is idempotent | `diot/transforms.py:19-62` | argued-only | No | Argument: `_safe_transform` first replaces runs of non-`[A-Za-z0-9_]` with `.` (56), then collapses dot runs with optional underscores to single `_` (57) and prefixes `_` only for a leading digit or a Python keyword (60-62). A string already in that normal form contains only `[A-Za-z0-9_]`, is not empty, and either starts with `_` or is not a digit/keyword, so the two substitutions and the prefix check are no-ops; special case `''` stays `''` (58-59). Bounded hypothesis search in `test_safe_transform_cache_matches_uncached` found no counterexample (search, not proof; the argument covers all strings). |
| INV-5 | `Diot(d).to_dict()` is a faithful recursive plain-dict/list/tuple copy for JSON-like data | `diot/utils.py:44-53` | proven | No | Argument: `to_dict` recurses on dict -> new dict, tuple -> new tuple, list -> new list (46-52) and returns scalars unchanged (53). Nested dicts/lists/tuples are converted to `Diot`/converted containers by `nest` (9-41). Passing property test `test_to_dict_roundtrip` (100 examples). |

## Details
### INV-1
- Invariant: `Diot.pop(name)` must find a key by its accessible/transformed name and keep the keymap consistent
- Location: `diot/diot.py:303-324`
- Status: **counterexample found**
- Optimization relevance: YES — stale keymap/containment affects config merges and any cache keyed on Diot lookups
- Evidence: Argument: for `Diot({'a-b': 1}, diot_transform='safe')`, `keymaps={'a_b': 'a-b'}` (`__init__` 193-202). `pop('a_b')`: line 319 maps `name` to `'a-b'`, then line 321 does `del keymaps['a-b']` (the mapped key instead of the keymap key `'a_b'`) → raises `KeyError('a-b')`. `pop('a-b')` (line 319 false) removes the dict entry but leaves `keymaps['a_b']='a-b'`; afterwards `'a_b' in d` is True (561-564). Minimized `xfail` tests: `test_pop_accessible_key_after_transform`, `test_contains_false_after_pop_original_key`.

### INV-2
- Invariant: Equal `Diot` objects must have equal hashes (Python hash/eq contract) when used as set elements / dict keys
- Location: `diot/diot.py:459-464`
- Status: **counterexample found**
- Optimization relevance: YES — any cache keyed by Diot values will miss for equal-but-distinct keys
- Evidence: Argument: `Diot` inherits content-based `dict.__eq__` but defines `__hash__ = id(self)` (459-464). `Diot(x=1) == Diot(x=1)` is True while `hash()` values differ; `{a, b}` has length 2 and `{a:1}[b]` misses. Minimized `xfail` test: `test_equal_diots_hash_equal`. The comment calls identity hashing 'the only safe choice' — that is a design trade-off (mutable mappings should normally be unhashable), recorded here as a design question.

### INV-3
- Invariant: `safe_transform` is a pure deterministic function of `(type(item), item)`; the memo `_SAFE_CACHE` never changes its result
- Location: `diot/transforms.py:15-47, 50-62`
- Status: **proven**
- Optimization relevance: YES — a global memo cache; key completeness matters
- Evidence: Argument: only exact `str`/`bytes` are cached (35); key is `(type(item), item)` (38); on miss it computes `_safe_transform(item)` (43) and stores it (46). The only other state change is `clear()` when full (44-45), which converts hits to misses but returns the same recomputed value. Passing hypothesis test `tests/test_invariants.py::test_safe_transform_cache_matches_uncached` (100 examples) also checks idempotence `safe_transform(safe_transform(s)) == safe_transform(s)`.

### INV-4
- Invariant: For `str`/`bytes` keys, `safe_transform` is idempotent
- Location: `diot/transforms.py:19-62`
- Status: **argued-only**
- Optimization relevance: No
- Evidence: Argument: `_safe_transform` first replaces runs of non-`[A-Za-z0-9_]` with `.` (56), then collapses dot runs with optional underscores to single `_` (57) and prefixes `_` only for a leading digit or a Python keyword (60-62). A string already in that normal form contains only `[A-Za-z0-9_]`, is not empty, and either starts with `_` or is not a digit/keyword, so the two substitutions and the prefix check are no-ops; special case `''` stays `''` (58-59). Bounded hypothesis search in `test_safe_transform_cache_matches_uncached` found no counterexample (search, not proof; the argument covers all strings).

### INV-5
- Invariant: `Diot(d).to_dict()` is a faithful recursive plain-dict/list/tuple copy for JSON-like data
- Location: `diot/utils.py:44-53`
- Status: **proven**
- Optimization relevance: No
- Evidence: Argument: `to_dict` recurses on dict -> new dict, tuple -> new tuple, list -> new list (46-52) and returns scalars unchanged (53). Nested dicts/lists/tuples are converted to `Diot`/converted containers by `nest` (9-41). Passing property test `test_to_dict_roundtrip` (100 examples).
