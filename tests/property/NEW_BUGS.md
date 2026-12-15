# New bugs found in current `diot`

These were found while designing/running the property tests against the current
code. Library code was not modified.

## 1. `deepcopy` of a frozen `Diot` raises `DiotFrozenError`

Minimal reproducer:

```python
from copy import deepcopy
from diot import Diot

d = Diot(a=1, diot_frozen=True)
c = deepcopy(d)
```

Expected: `c` is a detached deep copy equal to `d`, with the frozen metadata
preserved (`c.a == 1`, and mutating `c` still raises `DiotFrozenError`).
Actual: `deepcopy(d)` raises `DiotFrozenError: Cannot set item to a frozen
diot.` (`__deepcopy__` copies a frozen `__diot__` config into `out` before
populating `out` through `__setitem__`). Same for `diot_frozen="shallow"`.

## 2. `Diot.pop` / `OrderedDiot.pop` of an accessible transformed key raises `KeyError`

Minimal reproducer:

```python
from diot import Diot

d = Diot({"a_@_b": 1})
d.pop("a__b")
```

Expected: returns `1` and removes both the stored key `"a_@_b"` and its keymap
entry `"a__b"` (mirroring `__delitem__`).
Actual: raises `KeyError: 'a_@_b'`; in `Diot.pop`, `name` is reassigned to the
stored key and then used to delete `keymaps[name]`, but the keymap key is still
the accessible alias `"a__b"`. `OrderedDiot.pop` inherits the same failure.

## 3. `OrderedDiot` deletion by accessible transformed key raises `ValueError` and leaves stale `orderedkeys`

Minimal reproducer:

```python
from diot import OrderedDiot

od = OrderedDiot({"a_@_b": 1})
del od["a__b"]
```

Expected: removes the stored item and its ordered key, leaving an empty
`OrderedDiot`.
Actual: the underlying dict item and keymap are removed, then
`OrderedDiot.__delitem__` looks up `"a__b"` in `orderedkeys` (which contains
`"a_@_b"`) and raises `ValueError: 'a__b' is not in list`. The object is left
inconsistent: `list(od.keys()) == ['a_@_b']` while the item is gone, and
subsequent iteration/`items()` raises `KeyError: 'a_@_b'`.

## 4. `camel_case` transform crashes on the empty key

Minimal reproducer:

```python
from diot import Diot

Diot({"": 1}, diot_transform="camel_case")
```

Expected: key transformation succeeds consistently with `safe_transform("") ==
""` and `snake_case("") == ""` (empty key remains `""`).
Actual: raises `IndexError: string index out of range` inside
`inflection.camelize("", False)` from `diot.transforms.camel_case`.

## 5. Same-object assignment under a colliding transformed alias mutates and duplicates storage

Minimal reproducer:

```python
from diot import Diot

d = Diot({"a b": [1]})
same = d["a_b"]
d["a-b"] = same
```

Expected (matching the historical same-object assignment fix): assigning the
identical stored object under a colliding alias is a no-op; keymaps and stored
keys remain unchanged and `d["a_b"] is same`.
Actual: no `KeyError` is raised, but the keymap is rewritten from `{"a_b":
"a b"}` to `{"a_b": "a-b"}`, a duplicate `"a-b"` entry is added to the dict
(so `list(d) == ["a b", "a-b"]`), and the value is re-nested into a new list
(`d["a_b"] is same` is `False`).
