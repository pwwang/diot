# Diot Historical Fix to Property Test Mapping

- Repo: `diot`
- Branch: `property-tests`
- Base: `origin/master`
- Command: `/home/pwwang/github/diot/.venv/bin/python -m pytest tests/property -p no:cacheprovider -o addopts="" -q`
- Test count: 13
- Mapped commits: 12; unmapped commits: 6

## Tests

### `tests/property/test_diot_invariants.py::test_hash_identity_contract`

- **Invariant:** Diot and its subclasses are identity-hashable, with a hash that is stable across repeated calls, set/dict membership, and mutations.
- **Primary fix:** `b36904c24894af60d981ae343377c09186a1b978` - feat: implement __hash__ method for Diot to support hashability (Make Diot object hashable Fixes #6)
- **Pre-fix buggy behaviour the test should expose:** Before the fix Diot inherited dict's unhashable behaviour (__hash__ = None), so hash(), set membership and dict-key use raised TypeError.
- **Related commits:** `b36904c24894af60d981ae343377c09186a1b978`

### `tests/property/test_diot_invariants.py::test_missing_handler_callable_and_default_errors`

- **Invariant:** A diot_missing callable receives the missing key and the diot on both item and attribute access without inserting the key, while the default handler raises KeyError by item and AttributeError by attribute.
- **Primary fix:** `853e050fbd7dae90575ff700b41bb74f96a8a03f` - ✨ Add key missing handler (#3)
- **Pre-fix buggy behaviour the test should expose:** Before the key-missing handler was added, diot_missing was not consumed as configuration and missing keys always raised the default KeyError/AttributeError instead of invoking the handler.
- **Related commits:** `853e050fbd7dae90575ff700b41bb74f96a8a03f`

### `tests/property/test_diot_invariants.py::test_missing_handler_literal_defaults`

- **Invariant:** Any non-exception, non-callable diot_missing value (including falsy defaults such as 0, False and None) is returned directly for missing keys via both item and attribute access without inserting the key.
- **Primary fix:** `e49a81aadc2dc12274a8c6d067f6bc7b284a6999` - feat: allow directly using diot_missing as default value for missing key (#5)
- **Pre-fix buggy behaviour the test should expose:** Before the fix, non-None, non-exception diot_missing values were called as functions, raising TypeError instead of being returned as literal defaults.
- **Related commits:** `e49a81aadc2dc12274a8c6d067f6bc7b284a6999`, `853e050fbd7dae90575ff700b41bb74f96a8a03f`

### `tests/property/test_diot_invariants.py::test_missing_handler_exception_propagates_to_attribute`

- **Invariant:** Exceptions configured through diot_missing (class, instance, or raising callable) propagate identically from item and attribute access without being converted into AttributeError.
- **Primary fix:** `5b8b3886b9f5697b7723f609881e66dd8f5a479a` - fix: fix diot_missing exception not working for when key is accessed as attribute
- **Pre-fix buggy behaviour the test should expose:** Before the fix, __getattr__ caught every exception and raised AttributeError, hiding the configured diot_missing exception type and message on attribute access.
- **Related commits:** `5b8b3886b9f5697b7723f609881e66dd8f5a479a`, `853e050fbd7dae90575ff700b41bb74f96a8a03f`

### `tests/property/test_diot_invariants.py::test_deepcopy_preserves_config_and_is_independent`

- **Invariant:** deepcopy of a Diot preserves all __diot__ configuration metadata (nest types, transform, keymaps, missing handler) while producing independent content and independent mutable metadata.
- **Primary fix:** `d7eef336eadc9d428268388859abb1059937d92b` - 🐛 Fix deepcopy not copying metadata in `__diot__`
- **Pre-fix buggy behaviour the test should expose:** Before the fix, __deepcopy__ reconstructed the object from only nest/transform/frozen constructor arguments, dropping metadata such as the custom diot_missing handler and not deep-copying __diot__.
- **Related commits:** `d7eef336eadc9d428268388859abb1059937d92b`

### `tests/property/test_diot_invariants.py::test_update_recursively_merges_all_nested_levels`

- **Invariant:** update_recursively merges nested mappings recursively at every depth, preserving sibling keys not present in the update and leaving the update mapping unmodified.
- **Primary fix:** `1e7caf1cf667cea4e624a6a18a7ce669642beaf2` - 🚑 Fix update_recursively not upgrading the 2nd layer and on
- **Pre-fix buggy behaviour the test should expose:** Before the fix, update_recursively delegated to non-recursive update() for existing nested Diot values, replacing deeper dicts and dropping sibling keys beyond the second layer.
- **Related commits:** `1e7caf1cf667cea4e624a6a18a7ce669642beaf2`

### `tests/property/test_diot_invariants.py::test_transform_alias_same_object_assignment`

- **Invariant:** Assigning the identical stored object under a key whose transformed name collides with an existing key is allowed and keeps all access paths consistent, while assigning a different object raises KeyError without mutating the mapping or keymaps.
- **Primary fix:** `395290851a65e748679459709a435d6d9295605e` - 🐛 Fix transformable keys not allowed to assign with the same object
- **Pre-fix buggy behaviour the test should expose:** Before the fix, assigning the same object under a colliding transformed alias raised KeyError instead of being permitted.
- **Related commits:** `395290851a65e748679459709a435d6d9295605e`

### `tests/property/test_diot_invariants.py::test_nest_preserves_sequence_subclass_types`

- **Invariant:** Nesting preserves the concrete list/tuple subclass type of sequence values recursively while still converting contained dicts to the destination Diot type.
- **Primary fix:** `476c9646650c7669e71700f078da8b2b2723587d` - Keep orginal type of list in nest; Fix setdefault not adding keys for OrderedDiot
- **Pre-fix buggy behaviour the test should expose:** Before the fix, nest() rebuilt list values as plain lists and tuple values as plain tuples, losing user sequence subclass types.
- **Related commits:** `476c9646650c7669e71700f078da8b2b2723587d`

### `tests/property/test_diot_invariants.py::test_missing_rtoml_import_error_names_package`

- **Invariant:** When the optional rtoml dependency is missing, to_toml raises an ImportError whose message names rtoml (the package to install), both with and without an output filename.
- **Primary fix:** `fde37f5b9976bc0b57a1b3dd29d6e03cc8c84daf` - ✏️ Fix a typo in ImportError message
- **Pre-fix buggy behaviour the test should expose:** Before the fix, the ImportError message said 'toml' instead of 'rtoml', so it did not name the package that must be installed.
- **Related commits:** `fde37f5b9976bc0b57a1b3dd29d6e03cc8c84daf`

### `tests/property/test_ordered_invariants.py::test_ordereddiot_iteration_and_copy_preserve_order`

- **Invariant:** OrderedDiot iteration, reversed iteration, items/values views and copy() all follow and preserve the logical orderedkeys order even after front insertion shifts order away from dict insertion order.
- **Primary fix:** `a7c7b7cb08f8b11fa3c6929a7fb1968a4b89a87d` - Fix OrderedDict copy issue; Add iter for OrderedDict to keep order for iter(ODiot)
- **Pre-fix buggy behaviour the test should expose:** Before the fix, iter(OrderedDiot) fell back to dict iteration order and copy() passed a one-shot items() iterator to the constructor, so iteration and copied items could diverge from logical order or be lost.
- **Related commits:** `a7c7b7cb08f8b11fa3c6929a7fb1968a4b89a87d`

### `tests/property/test_ordered_invariants.py::test_ordereddiot_copy_has_independent_key_order`

- **Invariant:** An OrderedDiot copy has independent key-order bookkeeping: adding, deleting or inserting keys in the copy leaves the original order untouched and vice versa.
- **Primary fix:** `866dc30ba2bae48879741acd948a801f043a9b47` - Fix od copy
- **Pre-fix buggy behaviour the test should expose:** Before the fix, copy() shared the orderedkeys list between original and copy, so mutations to one leaked into the other's key order.
- **Related commits:** `866dc30ba2bae48879741acd948a801f043a9b47`

### `tests/property/test_ordered_invariants.py::test_ordereddiot_setdefault_registers_new_key_in_order`

- **Invariant:** OrderedDiot.setdefault registers a missing key in orderedkeys like item assignment (appending at the end) and returns it, while leaving existing keys' values and positions unchanged.
- **Primary fix:** `476c9646650c7669e71700f078da8b2b2723587d` - Keep orginal type of list in nest; Fix setdefault not adding keys for OrderedDiot
- **Pre-fix buggy behaviour the test should expose:** Before the fix, OrderedDiot inherited dict-style setdefault that bypassed OrderedDiot.__setitem__, adding the value to the underlying dict without registering the key in orderedkeys.
- **Related commits:** `476c9646650c7669e71700f078da8b2b2723587d`

### `tests/property/test_ordered_invariants.py::test_ordereddiot_pop_removes_or_preserves_order`

- **Invariant:** OrderedDiot.pop removes the popped existing key from orderedkeys, while popping a missing key (with default returning it, without default raising KeyError) leaves the key order and contents unchanged.
- **Primary fix:** `73f8bf28e1dbe54477f312d1c893130bd9f41ce0` - 🐛 Fix pop for OrderedDiot
- **Pre-fix buggy behaviour the test should expose:** Before the fix, popping a missing key with a default returned the default and then unconditionally searched orderedkeys, raising ValueError instead of preserving order.
- **Related commits:** `73f8bf28e1dbe54477f312d1c893130bd9f41ce0`

## Commits

| sha | date | module | subject | test / reason |
| --- | --- | --- | --- | --- |
| `96e5991c166e79766cecd6ab231187ef4f68ee28` | 2026-11-25 | `-` | ci: fix documentation workflow project installation (0.3.5) | CI workflow only (.github/workflows/docs.yml) - no runtime change |
| `b36904c24894af60d981ae343377c09186a1b978` | 2026-03-06 | `diot/diot.py` | feat: implement __hash__ method for Diot to support hashability (Make Diot object hashable Fixes #6) | `tests/property/test_diot_invariants.py::test_hash_identity_contract` |
| `e49a81aadc2dc12274a8c6d067f6bc7b284a6999` | 2025-04-18 | `diot/diot.py` | feat: allow directly using diot_missing as default value for missing key (#5) | `tests/property/test_diot_invariants.py::test_missing_handler_literal_defaults` |
| `2ee381de459244d63b0e18aab7a3062fc562e7fc` | 2025-04-18 | `diot/diot.py` | docs: update docstring to clarify diot_missing behavior for missing keys (#5) | docs/docstring only - no runtime change |
| `5b8b3886b9f5697b7723f609881e66dd8f5a479a` | 2025-04-18 | `diot/diot.py` | fix: fix diot_missing exception not working for when key is accessed as attribute | `tests/property/test_diot_invariants.py::test_missing_handler_exception_propagates_to_attribute` |
| `85e822aff31630a9130734cca4cda93c858ff769` | 2025-02-19 | `diot/diot.py` | fix: update type hints for better type checking and add py.typed for type support | typing/type-hint annotations and py.typed only - no runtime change |
| `d7eef336eadc9d428268388859abb1059937d92b` | 2023-10-20 | `diot/diot.py` | 🐛 Fix deepcopy not copying metadata in `__diot__` | `tests/property/test_diot_invariants.py::test_deepcopy_preserves_config_and_is_independent` |
| `1e7caf1cf667cea4e624a6a18a7ce669642beaf2` | 2023-06-24 | `diot/diot.py` | 🚑 Fix update_recursively not upgrading the 2nd layer and on | `tests/property/test_diot_invariants.py::test_update_recursively_merges_all_nested_levels` |
| `b648dc2ebc0167a65f6e2acba1644ac83073202b` | 2023-03-21 | `-` | 📝 Fix badges in README | docs only (README badges) |
| `73f8bf28e1dbe54477f312d1c893130bd9f41ce0` | 2023-03-21 | `diot/diot.py` | 🐛 Fix pop for OrderedDiot | `tests/property/test_ordered_invariants.py::test_ordereddiot_pop_removes_or_preserves_order` |
| `fde37f5b9976bc0b57a1b3dd29d6e03cc8c84daf` | 2022-05-09 | `diot/diot.py` | ✏️ Fix a typo in ImportError message | `tests/property/test_diot_invariants.py::test_missing_rtoml_import_error_names_package` |
| `853e050fbd7dae90575ff700b41bb74f96a8a03f` | 2021-09-22 | `diot/diot.py` | ✨ Add key missing handler (#3) | `tests/property/test_diot_invariants.py::test_missing_handler_callable_and_default_errors` |
| `c2a8ae318b3d29e77d9edcb77dce27a326e0b002` | 2021-09-20 | `diot/transforms.py` | 🚨 Fix linting | linting/blank-line formatting only - no runtime change |
| `395290851a65e748679459709a435d6d9295605e` | 2021-09-20 | `diot/diot.py` | 🐛 Fix transformable keys not allowed to assign with the same object | `tests/property/test_diot_invariants.py::test_transform_alias_same_object_assignment` |
| `0d8b7ebf47bdb83b649c32fa0c800cdbbab216fb` | 2020-10-05 | `diot/diot.py` | Fix linting | linting/line-wrapping formatting only - no runtime change |
| `866dc30ba2bae48879741acd948a801f043a9b47` | 2020-09-11 | `diot.py` | Fix od copy | `tests/property/test_ordered_invariants.py::test_ordereddiot_copy_has_independent_key_order` |
| `a7c7b7cb08f8b11fa3c6929a7fb1968a4b89a87d` | 2020-05-04 | `diot.py` | Fix OrderedDict copy issue; Add iter for OrderedDict to keep order for iter(ODiot) | `tests/property/test_ordered_invariants.py::test_ordereddiot_iteration_and_copy_preserve_order` |
| `476c9646650c7669e71700f078da8b2b2723587d` | 2020-01-11 | `diot.py` | Keep orginal type of list in nest; Fix setdefault not adding keys for OrderedDiot | `tests/property/test_diot_invariants.py::test_nest_preserves_sequence_subclass_types` |

## New bugs discovered

While writing these tests a bug in the current code was found and is documented with a minimal reproducer in `tests/property/NEW_BUGS.md`; library code was not patched here:

- 1. `deepcopy` of a frozen `Diot` raises `DiotFrozenError`

## Pre-fix verification (parent run)

Each test's `pre_fix_commit` was checked out in a temporary git worktree, `tests/property/` was copied there, and the test was run with the repository venv (`PYTHONPATH=<worktree>`). "failed" = an assertion failed on pre-fix code; "errored" = collection/import error because a symbol or API used by the test did not exist yet at the pre-fix commit. Raw results: `tests/property/verification.json`.

| test nodeid | pre-fix commit | result at pre-fix | observed |
|---|---|---|---|
| `tests/property/test_diot_invariants.py::test_hash_identity_contract` | `ca3a99a2add4b6f9d6ebd6b00ce3ddf421beaca8` | failed (assertion) at pre-fix | E   TypeError: unhashable type: 'Diot' |
| `tests/property/test_diot_invariants.py::test_missing_handler_callable_and_default_errors` | `72571722bbaf5475d15ea9389a1d00e44eddcaed` | failed (assertion) at pre-fix | E   Failing test case: test_missing_handler_callable_and_default_errors( |
| `tests/property/test_diot_invariants.py::test_missing_handler_literal_defaults` | `7b302b986fe41e498f84819287e07d1f3b6a6398` | failed (assertion) at pre-fix | E   (note: 1 other explicit example also failed with this error; use Verbosity.verbose to view) |
| `tests/property/test_diot_invariants.py::test_missing_handler_exception_propagates_to_attribute` | `350751f1b16d3296b6529b54c3a74300bbd8cbd5` | failed (assertion) at pre-fix | 1 failed in 4.96s |
| `tests/property/test_diot_invariants.py::test_deepcopy_preserves_config_and_is_independent` | `267f6a1c9c2c3b3f759c4bf4f0072792f2a6f335` | failed (assertion) at pre-fix | E       # The test always failed when commented parts were varied together. |
| `tests/property/test_diot_invariants.py::test_update_recursively_merges_all_nested_levels` | `fea74e7b08df016c625706ff49b24f91affd6ec3` | failed (assertion) at pre-fix | E     Use -v to get more diff |
| `tests/property/test_diot_invariants.py::test_transform_alias_same_object_assignment` | `a8160ed4460da68af26bd17d4b3e2867bd1a091f` | failed (assertion) at pre-fix | E       # The test always failed when commented parts were varied together. |
| `tests/property/test_diot_invariants.py::test_nest_preserves_sequence_subclass_types` | `b2e7b8b5d5367b39878f0b0925d6649fe23d5732` | failed (assertion) at pre-fix | E    +  where <class 'list'> = type([()]) |
| `tests/property/test_diot_invariants.py::test_missing_rtoml_import_error_names_package` | `d6234e868725a5ca6fdd202308694e19396d3936` | failed (assertion) at pre-fix | assert "rtoml" in message |
| `tests/property/test_ordered_invariants.py::test_ordereddiot_iteration_and_copy_preserve_order` | `d91917d8c2f1a7ad0416ddf2c1db1f90a13725fb` | failed (assertion) at pre-fix | E       # The test always failed when commented parts were varied together. |
| `tests/property/test_ordered_invariants.py::test_ordereddiot_copy_has_independent_key_order` | `22f5e60304efcbb199f71d1a461c65dd069890df` | failed (assertion) at pre-fix | E       pairs=[('ka', None)],  # or any other generated value |
| `tests/property/test_ordered_invariants.py::test_ordereddiot_setdefault_registers_new_key_in_order` | `b2e7b8b5d5367b39878f0b0925d6649fe23d5732` | failed (assertion) at pre-fix | E       # The test always failed when commented parts were varied together. |
| `tests/property/test_ordered_invariants.py::test_ordereddiot_pop_removes_or_preserves_order` | `78fe4f96bfd2e7a02517a2bd9b4f49463353341c` | failed (assertion) at pre-fix | E   Failing test case: test_ordereddiot_pop_removes_or_preserves_order( |

Summary: 13 mapped tests; failed (assertion): 13.
