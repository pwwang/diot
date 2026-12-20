# Change Log

## 0.3.7

- perf: speed up Diot construction, nesting and safe_transform lookup (construction ~1.6-3.3x faster) (#9)
- test: implicit invariants audit: proofs, argued-only invariants and minimized counterexamples (#8)
- test: add property tests for historical bug fixes (#10)

## 0.3.6

- perf: remember safe_transform results, ~1.6x faster config loading

## 0.3.5

- ci: update PyPI publish token secret from PYPI_TOKEN to PYPI_PASSWORD
- ci: add build step before publishing to PyPI
- perf: cut Diot construction cost 2.5x
- test: add test for full coverage

## 0.3.4

- refactor: use uv instead of poetry to manage dependencies
- refactor: add type hints to Diot class and utility functions

## 0.3.3

- chore: update __all__ to include all exported classes
- chore: update dependencies
- feat: implement __hash__ method for Diot to support hashability (Make Diot object hashable Fixes #6)
- docs: add 'Changelog' entry to navigation in mkdocs configuration
- feat: add Makefile to manage versioning and update changelog
