"""Utilities for diot"""
from typing import Any, Iterable, cast


class DiotFrozenError(Exception):
    """When try to modify a frozen diot"""


def _nest(
    value: Any,
    types_tuple: tuple[type, ...],
    has_list: bool,
    has_tuple: bool,
    has_dict: bool,
    dest_type: type,
    frozen: bool,
    direct_dict: bool = False,
) -> Any:
    if not isinstance(value, types_tuple):
        return value

    if (has_list and isinstance(value, list)) or (
        has_tuple and isinstance(value, tuple)
    ):
        # use value.__class__ to keep user-subclassed list or tuple
        out = [
            _nest(
                val,
                types_tuple,
                has_list,
                has_tuple,
                has_dict,
                dest_type,
                frozen,
                direct_dict,
            )
            for val in value
        ]
        try:
            return value.__class__(out)  # type: ignore[call-arg, operator]
        except Exception:  # pragma: no cover
            return out

    if has_dict and isinstance(value, dict):
        dct = cast(dict[Any, Any], value)
        if issubclass(dct.__class__, dest_type):
            return dct
        if direct_dict:
            return dest_type(dct)

        return dest_type(
            [
                (
                    key,
                    _nest(
                        val,
                        types_tuple,
                        has_list,
                        has_tuple,
                        has_dict,
                        dest_type,
                        frozen,
                    ),
                )
                for key, val in dct.items()
            ]
        )
    return value


def nest(
    value: Any,
    types: Iterable[type],
    dest_type: type,
    frozen: bool,
) -> Any:
    """Convert values with certain types recursively"""
    # nothing to convert
    if not types:
        return value
    types_tuple = types if isinstance(types, tuple) else tuple(types)
    if not isinstance(value, types_tuple):
        return value
    return _nest(
        value,
        types_tuple,
        list in types_tuple,
        tuple in types_tuple,
        dict in types_tuple,
        dest_type,
        frozen,
    )


def to_dict(value: Any) -> Any:
    """Convert converted Diot objects back to dict"""
    if isinstance(value, dict):
        d = cast(dict[Any, Any], value)
        return {key: to_dict(val) for key, val in d.items()}
    if isinstance(value, tuple):
        return tuple(to_dict(val) for val in cast(tuple[Any, ...], value))
    if isinstance(value, list):
        return [to_dict(val) for val in cast(list[Any], value)]
    return value
