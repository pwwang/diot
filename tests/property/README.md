# Diot property tests

Property tests encoding general invariants restored by historical bug fixes in
`diot`: hashability, missing-key handlers, deepcopy metadata preservation,
recursive updates, transform-alias assignment, sequence-subclass nesting, and
OrderedDiot order/copy/pop/setdefault behavior.

Run the suite from the worktree root:

```sh
/home/pwwang/github/diot/.venv/bin/python -m pytest tests/property -p no:cacheprovider -o addopts="" -q
```

Tests use Hypothesis with `@settings(max_examples=50, deadline=None, database=None)`.
They are offline and deterministic, use no sleeps or network, and touch no
temporary files outside `tmp_path` (currently none are needed).
