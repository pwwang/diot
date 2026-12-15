"""Key transforms for diot

@Attribute:
    TRANSFORMS: Builtin transforms
"""
from typing import Dict, Callable, Union
import re
import keyword

# Keys are transformed far more often than they are distinct: building one
# Diot of N keys transforms each key several times, so a config with a few
# thousand keys makes millions of identical calls. The regexes below dominate
# the profile, so remembering results is the single biggest win in Diot.
# Exact str and exact bytes never compare equal in Python, so bare items can be
# keyed directly without allocating a (type, item) wrapper tuple per lookup.
_SAFE_CACHE: Dict[Union[str, bytes], str] = {}
_SAFE_CACHE_MAX = 8192

_RE_NON_WORD = re.compile(r'[^A-Za-z0-9_]+')
_RE_DOTS = re.compile(r'_?\.+|\.+_?')
_KEYWORDS = frozenset(keyword.kwlist)


def safe_transform(item: str) -> str:
    """Transform an arbitrary key into a safe key for dot notation

    Examples:
        >>> safe_transform("a,b")   # a_b
        >>> safe_transform("a_,_b") # a__b
        >>> safe_transform("in")    # _in

    Args:
        item: The item to be transformed

    Returns:
        The safely-transformed item
    """
    # Only exact str and bytes are remembered: other objects may change their
    # str() representation between calls, so their result must not be reused.
    t = type(item)
    if t is not str and t is not bytes:
        return _safe_transform(item)

    hit = _SAFE_CACHE.get(item)
    if hit is not None:
        return hit

    out = _safe_transform(item)
    if len(_SAFE_CACHE) >= _SAFE_CACHE_MAX:
        _SAFE_CACHE.clear()
    _SAFE_CACHE[item] = out
    return out


def _safe_transform(item: str) -> str:
    """Transform a key, without remembering the result"""
    # // support bytes transform to keys in bytes?
    if isinstance(item, bytes):
        item = item.decode("utf-8")
    item = str(item)
    item = _RE_NON_WORD.sub('.', item)
    item = _RE_DOTS.sub('_', item)
    if not item:
        return ''
    return ('_' + item
            if '0' <= item[0] <= '9' or item in _KEYWORDS
            else item)


def camel_case(item: str) -> str:
    """Transform item to camel case format

    The item will be first safely-transformed.

    Examples:
        >>> camel_case('one_two')   # oneTwo
        >>> camel_case('_one')      # _one
        >>> camel_case('o_one')     # oOne

    Args:
        item: The item to be transformed

    Returns:
        The camel_case-transformed item
    """
    import inflection

    item = safe_transform(item)
    return inflection.camelize(item, False)


def snake_case(item: str) -> str:
    """Transform item to snake case

    The item will be first safely-transformed.

    Examples:
        >>> snake_case('oneTwo')   # one_two
        >>> snake_case('One')      # one
        >>> snake_case('1One')     # _1_one

    Args:
        item: The item to be transformed

    Returns:
        The snake_case-transformed item
    """
    import inflection

    item = safe_transform(item)
    return inflection.underscore(item)


def upper_case(item: str) -> str:
    """Transform item to upper case

    The item will be first safely-transformed.

    Examples:
        >>> upper_case('oneTwo')   # ONETWO
        >>> upper_case('One')      # ONE
        >>> upper_case('1One')     # _1ONE

    Args:
        item: The item to be transformed

    Returns:
        The uppercase-transformed item
    """
    item = safe_transform(item)
    return item.upper()


def lower_case(item: str) -> str:
    """Transform item to lower case

    The item will be first safely-transformed.

    Examples:
        >>> lower_case('ONETWO')   # onetwo
        >>> lower_case('One')      # one
        >>> lower_case('1One')     # _1one

    Args:
        item: The item to be transformed

    Returns:
        The lowercase-transformed item
    """
    item = safe_transform(item)
    return item.lower()


TRANSFORMS: Dict[str, Callable[[str], str]] = dict(
    safe=safe_transform,
    safe_transform=safe_transform,
    camel_case=camel_case,
    camelCase=camel_case,
    snake_case=snake_case,
    upper=upper_case,
    lower=lower_case,
    upper_case=upper_case,
    lower_case=lower_case,
    uppercase=upper_case,
    lowercase=lower_case,
    UPPERCASE=upper_case,
    UPPER_CASE=upper_case,
)
