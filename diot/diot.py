"""diot module"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from os import PathLike
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    Iterable,
    Iterator,
    Optional,
    Tuple,
    Union,
    cast,
)

from .transforms import TRANSFORMS, _SAFE_CACHE, safe_transform
from .utils import DiotFrozenError, _nest, nest, to_dict

if TYPE_CHECKING:
    from argparse import Namespace


class _DiotMissingDefault:
    """The default value for diot_missing"""

    # Make it a singleton
    __slots__ = ()
    __instance = None

    def __new__(cls):
        if cls.__instance is None:
            cls.__instance = super().__new__(cls)
        return cls.__instance


# The default value for diot_missing
# When accessed with d.a, an AttributeError will be raised
# When accessed with d['a'], a KeyError will be raised
# This class makes it pickable than object
DIOT_MISSING_DEFAULT = _DiotMissingDefault()


def _unpickle_diot(
    cls: type[Diot],
    items: list[tuple[Any, Any]],
    transform: Any,
    nest_types: Any,
    frozen: Any,
    missing: Any,
) -> Diot:
    return cls(
        items,
        diot_transform=transform,
        diot_nest=nest_types,
        diot_frozen=frozen,
        diot_missing=missing,
    )


class Diot(dict[str, Any]):
    """Dictionary with dot notation

    Examples:
        >>> d = Diot(a=1, b=2)
        >>> d.a = 2
        >>> d['a'] = 2
        >>> d.a        # 2
        >>> d['a']     # 2
        >>> d.pop('a') # 2
        >>> d.pop('x', 1) # 1
        >>> d.popitem()   # ('b', 2)
        >>> d.update(a=3, b=4)    # {'a': 3, 'b': 4}
        >>> d | {'a': 1, 'b': 2}  # {'a': 1, 'b': 2} (d unchanged)
        >>> d |= {'a': 1, 'b': 2} # d == {'a': 1, 'b': 2}
        >>> del d.a
        >>> del d['b']
        >>> d.freeze()
        >>> d.a = 1  # DiotFrozenError
        >>> d.unfreeze()
        >>> d.a = 1  # ok
        >>> d.setdefault('b', 2)
        >>> 'b' in d
        >>> d.copy()
        >>> d.deepcopy()

    Args:
        *args: Anything that can be sent to dict construct
        **kwargs: keyword argument that can be sent to dict construct
            Some diot configurations can also be passed, including:
            diot_nest: Types to nestly convert values
            diot_transform: The transforms for keys
            diot_frozen: Whether to generate a frozen diot.
                True: freeze the object recursively if there are Diot objects
                in descendants
                False: Don'f freeze
                'shallow': Only freeze at depth = 1
            diot_missing: How to deal with missing keys when accessing them
                - An exception class or object to raise
                - A custom function with first argument the key and second
                    the diot object.
                - Other values will be used as the default value directly
    """

    # `__diot__` must NOT be a slot. It is stored in the instance __dict__ by
    # __init__ and __deepcopy__, and an unset slot descriptor shadows that dict
    # entry: every `self.__diot__` read then raised AttributeError and fell back
    # into __getattr__, which showed up as ~14M fallback calls per run.
    __slots__ = ("__dict__",)

    @classmethod
    def from_namespace(
        cls,
        namespace: Namespace,
        recursive: bool = True,
        diot_nest: Union[bool, Iterable[type]] = True,
        diot_transform: Union[Callable[[str], str], str] = "safe",
        diot_frozen: Union[bool, str] = False,
        diot_missing: Any = DIOT_MISSING_DEFAULT,
    ) -> Diot:
        """Get a Diot object from an argparse namespace

        Example:
        >>> from argparse import Namespace
        >>> Diot.from_namespace(Namespace(a=1, b=2))

        Args:
            namespace: The namespace object
            recursive: Do it recursively?
            diot_nest: Types to nestly convert values
            diot_transform: The transforms for keys
            diot_frozen: Whether to generate a frozen diot.
                - True: freeze the object recursively if there are Diot objects
                in descendants
                - False: Don'f freeze
                - `shallow`: Only freeze at depth = 1
            diot_missing: How to deal with missing keys when accessing them
                - An exception class or object to raise
                - A custom function with first argument the key and second
                    the diot object.
                - Other values will be used as the default value directly
        Returns:
            The converted diot object.
        """
        from argparse import Namespace

        ret = cls(
            {
                key: val
                for key, val in vars(namespace).items()
                if not key.startswith("__")
            },
            diot_nest=diot_nest,
            diot_transform=diot_transform,
            diot_frozen=diot_frozen,
            diot_missing=diot_missing,
        )
        if not recursive:
            return ret

        for key, value in ret.items():
            if isinstance(value, Namespace):
                ret[key] = cls.from_namespace(value)
        return ret

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        if kwargs:
            diot_nest = kwargs.pop("diot_nest", True)
            diot_transform = kwargs.pop("diot_transform", safe_transform)
            diot_frozen = kwargs.pop("diot_frozen", False)
            diot_missing = kwargs.pop("diot_missing", DIOT_MISSING_DEFAULT)
            if isinstance(diot_transform, str):
                diot_transform = TRANSFORMS[diot_transform]
        else:
            diot_nest = True
            diot_transform = safe_transform
            diot_frozen = False
            diot_missing = DIOT_MISSING_DEFAULT

        types: list[type] = (
            [dict, list, tuple]
            if diot_nest is True
            else []
            if diot_nest is False
            else diot_nest
            if isinstance(diot_nest, list)
            else list(diot_nest)
            if isinstance(diot_nest, tuple)
            else [diot_nest]
        )

        keymaps: dict[str, Any] = {}
        inst_dict = self.__dict__
        diot_cfg = inst_dict.get("__diot__")
        if diot_cfg is not None and "transform" in diot_cfg:
            # Already initialized (an explicit repeated __init__ call); keep
            # the old idempotent behavior without a per-instance flag.
            return
        if diot_cfg is None:
            diot_cfg = {
                "keymaps": keymaps,
                "nest": types,
                "transform": diot_transform,
                "frozen": False,
                "missing": diot_missing,
            }
            inst_dict["__diot__"] = diot_cfg
        else:
            diot_cfg["keymaps"] = keymaps
            diot_cfg["nest"] = types
            diot_cfg["transform"] = diot_transform
            diot_cfg["frozen"] = False
            diot_cfg["missing"] = diot_missing

        # The generator expression here allocated a generator object on every
        # construction (785k per run, ~1s of pure overhead). `args` is forwarded
        # unchanged unless a None is actually present, which is the rare case.
        if args or kwargs:
            if args and None in args:
                args = tuple(arg for arg in args if arg is not None)
            dict.__init__(self, *args, **kwargs)

        if not self:
            diot_cfg["frozen"] = diot_frozen
            return

        cache_get = _SAFE_CACHE.get if diot_transform is safe_transform else None
        for key in self:
            transformed_key = (
                cache_get(key)
                if cache_get is not None and isinstance(key, str)
                else None
            )
            if transformed_key is None:
                transformed_key = diot_transform(key)
            if transformed_key in keymaps:
                raise KeyError(
                    f"Keys {keymaps[transformed_key]!r} and "
                    f"{key!r} will be transformed to the same attribute. "
                    "Either change one of them or use a different "
                    "diot_transform function."
                )
            keymaps[transformed_key] = key

        # nest values
        cls = self.__class__
        if type(self).__setitem__ is Diot.__setitem__:
            # Writing through self[key] used to nest twice: once here and again
            # inside __setitem__. Nest once and store the result directly, which
            # also skips the keymap lookups __setitem__ repeats for a known key.
            if types:
                types_tuple = tuple(types)
                has_list = list in types_tuple
                has_tuple = tuple in types_tuple
                has_dict = dict in types_tuple
                direct_dict = (
                    cls.__init__ is Diot.__init__
                    and types_tuple == (dict, list, tuple)
                )
                for key in self:
                    value = dict.__getitem__(self, key)
                    if isinstance(value, types_tuple):
                        nested = _nest(
                            value,
                            types_tuple,
                            has_list,
                            has_tuple,
                            has_dict,
                            cls,
                            False,
                            direct_dict,
                        )
                        if nested is not value:
                            dict.__setitem__(self, key, nested)
        else:
            # A subclass overrides __setitem__ (OrderedDiot records key order, and
            # user subclasses may do more). Keep the original dispatch for those.
            for key in self:
                self[key] = nest(self[key], types, cls, False)

        diot_cfg["frozen"] = diot_frozen

    def __setattr__(self, name: str, value: Any) -> None:
        diot_cfg = self.__diot__
        if diot_cfg["frozen"]:
            raise DiotFrozenError("Cannot set attribute to a frozen diot.")
        if type(self).__setitem__ is Diot.__setitem__:
            self[name] = value
        else:
            self[name] = nest(
                value,
                diot_cfg["nest"],
                self.__class__,
                diot_cfg["frozen"],
            )

    def __setitem__(self, name: str, value: Any) -> None:
        diot_cfg = self.__diot__
        if diot_cfg["frozen"]:
            raise DiotFrozenError("Cannot set item to a frozen diot.")

        transform = diot_cfg["transform"]
        keymaps = diot_cfg["keymaps"]
        transformed_key = (
            _SAFE_CACHE.get(name)
            if transform is safe_transform and isinstance(name, str)
            else None
        )
        if transformed_key is None:
            transformed_key = transform(name)
        if (
            transformed_key in keymaps
            and transformed_key != name
            and keymaps[transformed_key] != name
            and value is not self[transformed_key]
        ):
            raise KeyError(
                f"{name!r} will be transformed to the same attribute as "
                f"{keymaps[transformed_key]!r}. "
                "Either use a different name or "
                "a different diot_transform function."
            )
        keymaps[transformed_key] = name
        types = diot_cfg["nest"]
        dict.__setitem__(
            self,
            name,
            nest(value, types, self.__class__, diot_cfg["frozen"] is True)
            if types
            else value,
        )

    def __getattr__(self, name: str) -> Any:
        if name == "__diot__":
            return self.__dict__["__diot__"]
        try:
            return self[name]
        except Exception as exc:
            # if self.__diot__["missing"] is DIOT_MISSING_DEFAULT:
            # In case it is picked somewhere else
            if isinstance(self.__diot__["missing"], _DiotMissingDefault):
                raise AttributeError(
                    f"{self.__class__.__name__} object has no attribute {name!r}"
                ) from None

            raise exc from None

    def __getitem__(self, name: str) -> Any:
        diot_cfg = self.__diot__
        original_key = diot_cfg["keymaps"].get(name, name)
        try:
            return dict.__getitem__(self, original_key)
        except KeyError as keyerr:
            missing_handler = diot_cfg["missing"]
            # if self.__diot__["missing"] is DIOT_MISSING_DEFAULT:
            # In case it is picked somewhere else
            if isinstance(missing_handler, _DiotMissingDefault):
                raise

            if isinstance(missing_handler, Exception):
                raise missing_handler from None
            if (
                isinstance(missing_handler, type)
                and issubclass(missing_handler, Exception)
            ):
                raise missing_handler(str(keyerr)) from None

            if callable(missing_handler):
                return missing_handler(name, self)  # type: ignore

            return cast(Any, missing_handler)

    def pop(self, name: str, *value: Any) -> Any:
        """Pop a key from the object and return the value. If key does not
        exist, return the given default value

        Args:
            name: The key
            value: The default value to return if the key does not exist

        Returns:
            The value corresponding to the name or the default value

        Raises:
            DiotFrozenError: when try to pop from a frozen diot
        """
        if self.__diot__["frozen"]:
            raise DiotFrozenError("Cannot pop a frozen diot.")
        if name in self.__diot__["keymaps"]:
            name = self.__diot__["keymaps"][name]
            del self.__diot__["keymaps"][name]
        if value:
            return super().pop(name, value[0])
        return super().pop(name)

    def popitem(self) -> Tuple[str, Any]:
        """Pop last item from the object

        Returns:
            A tuple of key and value

        Raises:
            DiotFrozenError: when try to pop from a frozen diot
        """
        if self.__diot__["frozen"]:
            raise DiotFrozenError("Cannot popitem of a frozen diot.")
        key, val = super().popitem()
        if key in self.__diot__["keymaps"]:
            del self.__diot__["keymaps"][key]
        else:
            del self.__diot__["keymaps"][self.__diot__["transform"](key)]
        return key, val

    def update(self, *value: Any, **kwargs: Any) -> None:
        """Update the object. Shortcut: `|=`

        Args:
            args: args that can be sent to dict to update the object
            kwargs: kwargs that can be sent to dict to update the object

        Raises:
            DiotFrozenError: when try to update a frozen diot
        """
        if self.__diot__["frozen"]:
            raise DiotFrozenError("Cannot update a frozen diot.")

        dict_to_update = dict(*value, **kwargs)
        for key, val in dict_to_update.items():
            self[key] = nest(val, self.__diot__["nest"], type(self), False)

    def update_recursively(self, *value: Any, **kwargs: Any) -> None:
        """Update the object. Shortcut: `|=`

        Args:
            args: args that can be sent to dict to update the object
            kwargs: kwargs that can be sent to dict to update the object

        Raises:
            DiotFrozenError: when try to update a frozen diot
        """
        if self.__diot__["frozen"]:
            raise DiotFrozenError("Cannot update a frozen diot.")

        dict_to_update = dict(*value, **kwargs)
        for key, val in dict_to_update.items():
            if (
                key not in self
                or not isinstance(self[key], type(self))
                or not isinstance(val, dict)
            ):
                self[key] = nest(
                    val,
                    self.__diot__["nest"],
                    type(self),
                    False,
                )
            else:
                self[key].update_recursively(val)

    def __or__(self, other: dict[str, Any]) -> "Diot":  # type: ignore[override]
        ret = self.copy()
        ret.update(other)
        return ret

    def __ior__(self, other: dict[str, Any]) -> "Diot":  # type: ignore[override]
        self.update(other)
        return self

    def __delitem__(self, name: str) -> None:
        if self.__diot__["frozen"]:
            raise DiotFrozenError("Cannot delete from a frozen diot.")
        if name in self.__diot__["keymaps"]:
            super().__delitem__(self.__diot__["keymaps"][name])
            del self.__diot__["keymaps"][name]
        else:
            super().__delitem__(name)
            del self.__diot__["keymaps"][self.__diot__["transform"](name)]

    __delattr__ = __delitem__

    def _repr(self, hide: Any = None, items: str = "dict") -> str:
        """Compose the repr for the object. If the config item is default, hide
        it. If argument hide is specified, hide that item anyway"""
        diot_class = self.__class__.__name__
        diot_transform = self.__diot__["transform"]
        for key, val in TRANSFORMS.items():
            if val is diot_transform:
                diot_transform = key
                break
        diot_transform = (
            None
            if diot_transform == "safe" or hide == "transform"
            else diot_transform
        )
        diot_transform = (
            ""
            if diot_transform is None
            else f", diot_transform={diot_transform}"
        )
        diot_nest = ",".join(
            sorted(dn.__name__ for dn in self.__diot__["nest"])
        )
        diot_nest = (
            None
            if diot_nest == "dict,list,tuple" or hide == "next"
            else diot_nest
        )
        diot_nest = "" if diot_nest is None else f", diot_nest={diot_nest}"
        diot_frozen = (
            None
            if self.__diot__["frozen"] is False or hide == "frozen"
            else self.__diot__["frozen"]
        )
        diot_frozen = (
            "" if diot_frozen is None else f", diot_frozen={diot_frozen}"
        )
        diot_items = self if items == "dict" else list(self.items())
        return (
            f"{diot_class}({diot_items}"
            f"{diot_transform}{diot_nest}{diot_frozen})"
        )

    def __repr__(self) -> str:
        return self._repr()

    def __str__(self) -> str:
        return repr(dict(self))

    def __hash__(self) -> int:  # type: ignore[override]
        # dict sets __hash__ = None; restore identity-based hashing so Diot
        # objects can be used in sets and as dict keys.  Identity hashing is
        # the only safe choice for a mutable mapping because the contents can
        # change after the object is inserted into a set/dict.
        return id(self)

    def freeze(self, frozen: Union[str, bool] = "shallow") -> None:
        """Freeze the diot object

        Args:
            frozen: The frozen argument indicating how to freeze:
                shallow: only freeze at depth=1
                True: freeze recursively if there are diot objects in children
                False: Disable freezing
        """
        self.__diot__["frozen"] = frozen
        if frozen is True:
            for val in self.values():
                if isinstance(val, Diot):
                    val.freeze(True)

    def unfreeze(self, recursive: bool = False) -> None:
        """Unfreeze the diot object

        Args:
            recursive: Whether unfreeze all diot objects recursively
        """
        self.__diot__["frozen"] = False
        if recursive:
            for val in self.values():
                if isinstance(val, Diot):
                    val.unfreeze(True)

    @contextmanager
    def thaw(self, recursive: bool = False):
        """A context manager for temporarily change the diot

        Args:
            recursive: Whether unfreeze all diot objects recursively

        Yields:
            self, the reference to this diot.
        """
        self.unfreeze(recursive)
        yield self
        self.freeze(recursive or "shallow")

    def setdefault(  # type: ignore[override]
        self,
        name: str,
        value: Any,
    ) -> Any:
        """Set a default value to a key

        Args:
            name: The key name
            value: The default value

        Returns:
            The existing value or the value passed in

        Raises:
            DiotFrozenError: when try to set default to a frozen diot
        """
        if self.__diot__["frozen"]:
            raise DiotFrozenError("Cannot setdefault to a frozen diot.")
        if name in self:
            return self[name]
        self[name] = value
        return self[name]

    def accessible_keys(self) -> Iterable[str]:
        """Get the converted keys

        Returns:
            The accessible (transformed) keys
        """
        return cast(dict[str, str], self.__diot__["keymaps"]).keys()

    def get(self, name: str, value: Any = None) -> Any:
        """Get the value of a key name

        Args:
            name: The key name
            value: The value to return if the key does not exist

        Returns:
            The corresponding value or the value passed in if the key does
            not exist
        """
        name = self.__diot__["keymaps"].get(name, name)
        return super().get(
            name,
            nest(
                value,
                self.__diot__["nest"],
                self.__class__,
                self.__diot__["frozen"] is True,
            ),
        )

    def __contains__(self, name: Any) -> bool:
        if name in self.__diot__["keymaps"]:
            return True
        return super().__contains__(name)

    def clear(self) -> None:
        """Clear the object"""
        if self.__diot__["frozen"]:
            raise DiotFrozenError("Cannot clear a frozen diot.")
        super().clear()
        self.__diot__["keymaps"].clear()

    def copy(self) -> Diot:
        """Shallow copy the object

        Returns:
            The copied object
        """
        return self.__class__(
            list(self.items()),
            diot_nest=self.__diot__["nest"],
            diot_transform=self.__diot__["transform"],
            diot_frozen=self.__diot__["frozen"],
            diot_missing=self.__diot__["missing"],
        )

    __copy__ = copy

    def __deepcopy__(self, memo: Optional[Dict[int, Any]] = None) -> Diot:
        out = self.__class__()
        out.__dict__["__diot__"] = deepcopy(self.__diot__)

        memo = memo or {}
        memo[id(self)] = out
        for key, value in self.items():
            out[key] = deepcopy(value, memo)
        return out

    # for pickling and unpickling
    def __reduce_ex__(self, protocol: Any) -> tuple[Any, ...]:
        diot_cfg = self.__diot__
        return (
            _unpickle_diot,
            (
                self.__class__,
                list(self.items()),
                diot_cfg["transform"],
                diot_cfg["nest"],
                diot_cfg["frozen"],
                diot_cfg["missing"],
            ),
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        Turn the Box and sub Boxes back into a native
        python dictionary.

        Returns:
            The converted python dictionary
        """
        return to_dict(self)

    dict = as_dict = to_dict

    def to_json(
        self,
        filename: Optional[Union[str, PathLike[str]]] = None,
        encoding: str = "utf-8",
        errors: str = "strict",
        **json_kwargs: Any,
    ) -> Optional[str]:
        """Convert to a json string or save it to json file

        Args:
            filename: The filename to save the json to, if not given a json
                string will be returned
            encoding: The encoding for saving to file
            errors: The errors handling for saveing to file
                See python's open function
            **json_kwargs: Other kwargs for json.dumps

        Returns:
            The json string with filename is not given
        """
        import json

        json_dump = json.dumps(
            self.to_dict(), ensure_ascii=False, **json_kwargs
        )
        if not filename:
            return json_dump
        with open(filename, "w", encoding=encoding, errors=errors) as fjs:
            fjs.write(json_dump)
        return None

    json = as_json = to_json

    def to_yaml(
        self,
        filename: Optional[Union[str, PathLike[str]]] = None,
        default_flow_style: bool = False,
        encoding: str = "utf-8",
        errors: str = "strict",
        **yaml_kwargs: Any,
    ) -> Optional[str]:
        """Convert to a yaml string or save it to yaml file

        Args:
            filename: The filename to save the yaml to, if not given a yaml
                string will be returned
            default_flow_style: The default flow style for yaml dumping
                See `yaml.dump`
            encoding: The encoding for saving to file
            errors: The errors handling for saveing to file
                See python's open function
            **yaml_kwargs: Other kwargs for `yaml.dump`

        Returns:
            The yaml string with filename is not given
        """
        try:
            import yaml  # type: ignore[import]
        except ImportError:  # pragma: no cover
            raise ImportError(
                "You need pyyaml installed to export Diot as yaml."
            ) from None
        yaml_dump = self.to_dict()
        if not filename:
            return yaml.dump(  # type: ignore
                yaml_dump, default_flow_style=default_flow_style, **yaml_kwargs
            )
        with open(filename, "w", encoding=encoding, errors=errors) as fyml:
            yaml.dump(
                yaml_dump,
                stream=fyml,
                default_flow_style=default_flow_style,
                **yaml_kwargs,
            )
        return None

    yaml = as_yaml = to_yaml

    def to_toml(
        self,
        filename: Optional[Union[str, PathLike[str]]] = None,
        encoding: str = "utf-8",
        errors: str = "strict",
    ) -> Optional[str]:
        """Convert to a toml string or save it to toml file

        Args:
            filename: The filename to save the toml to, if not given a toml
                string will be returned
            encoding: The encoding for saving to file
            errors: The errors handling for saveing to file
                See python's open function

        Returns:
            The toml string with filename is not given
        """
        try:
            import rtoml  # type: ignore[import]
        except ImportError:  # pragma: no cover
            raise ImportError(
                "You need rtoml installed to export Diot as toml."
            ) from None
        toml_dump = self.to_dict()
        if not filename:
            return rtoml.dumps(toml_dump)
        with open(filename, "w", encoding=encoding, errors=errors) as ftml:
            rtoml.dump(toml_dump, ftml)
        return None

    toml = as_toml = to_toml


class CamelDiot(Diot):
    """With camel case conversion"""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["diot_transform"] = TRANSFORMS["camel_case"]
        super().__init__(*args, **kwargs)

    def __repr__(self) -> str:
        return self._repr(hide="transform")


class SnakeDiot(Diot):
    """With snake case conversion"""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["diot_transform"] = TRANSFORMS["snake_case"]
        super().__init__(*args, **kwargs)

    def __repr__(self) -> str:
        return self._repr(hide="transform")


class FrozenDiot(Diot):
    """The frozen diot"""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["diot_frozen"] = True
        super().__init__(*args, **kwargs)

    def __repr__(self) -> str:
        return self._repr(hide="frozen")


class OrderedDiot(Diot):
    """With key order preserved"""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.__dict__.setdefault("__diot__", {})
        self.__diot__["orderedkeys"] = [
            key[0] if isinstance(key, tuple) else key
            for arg in args
            for key in arg
        ] + [key for key in kwargs if not key.startswith("diot_")]
        super().__init__(*args, **kwargs)

    def __repr__(self):
        return self._repr(items="items")

    def __setitem__(self, name: str, value: Any) -> None:
        super().__setitem__(name, value)
        if name not in self.__diot__["orderedkeys"]:
            self.__diot__["orderedkeys"].append(name)

    def items(self) -> Iterator[Tuple[str, Any]]:  # type: ignore[override]
        """Get the items in the order of the keys

        Returns:
            The items (key-value) of the object
        """
        orderedkeys = cast(list[str], self.__diot__["orderedkeys"])
        return ((key, self[key]) for key in orderedkeys)

    def insert(
        self,
        position: Optional[int],
        name: Union[str, Tuple[str, Any], Dict[str, Any]],
        value: Any = None,
    ) -> None:
        """Insert an item to certain position

        Args:
            position: The position where the name-value pair to be inserted
            name: The key name to be inserted
                It could also be a tuple of key-value pair. In such a case,
                value is ignored.
                It could be an ordered dictionary as well
            value: The value to be inserted

        Raises:
            ValueError: when try to pass a value if name is key-value pair or
                a dictonary.
            ValueError: when name is a tuple but not with 2 elements
        """
        if position is None:
            position = len(self)

        if isinstance(name, tuple):  # key-value pair
            if value is not None:
                raise ValueError(
                    "Unnecessary value provided when key-value pair is passed."
                )
            if len(name) != 2:
                raise ValueError(
                    "Expecting a key-value pair (tuple with 2 elements)."
                )
            name, value = name
            self.__diot__["orderedkeys"].insert(position, name)
            self[name] = value

        elif isinstance(name, dict):
            if value is not None:
                raise ValueError(
                    "Unnecessary value provided when "
                    "a ordered-dictionary passed."
                )
            self.__diot__["orderedkeys"][position:position] = list(name.keys())
            for key, val in name.items():
                self[key] = val

        else:
            self.__diot__["orderedkeys"].insert(position, name)
            self[name] = value

    def insert_before(
        self, existing_key: str, name: str, value: Any = None
    ) -> None:
        """Insert items before the specified key

        Args:
            existing_key: The key where the new elements to be inserted before
            name: The key name to be inserted
            value: The value to be inserted
                Same as name and value arguments for `insert`

        Raises:
            KeyError: when existing key does not exist
            KeyError: when name is an existing key
        """
        try:
            position = self.__diot__["orderedkeys"].index(existing_key)
        except ValueError:
            raise KeyError("No such key: %s" % existing_key) from None
        if name in self.__diot__["orderedkeys"]:
            raise KeyError("Key already exists: %s" % name)
        self.insert(position, name, value)

    def insert_after(
        self, existing_key: str, name: str, value: Any = None
    ) -> None:
        """Insert items after the specified key

        Args:
            existing_key: The key where the new elements to be inserted after
            name: The key name to be inserted
            value: The value to be inserted
                Same as name and value arguments for `insert`

        Raises:
            KeyError: when existing key does not exist
            KeyError: when name is an existing key
        """
        try:
            position = self.__diot__["orderedkeys"].index(existing_key)
        except ValueError:
            raise KeyError("No such key: %s" % existing_key) from None
        if name in self.__diot__["orderedkeys"]:
            raise KeyError("Key already exists: %s" % name)
        self.insert(position + 1, name, value)

    def keys(self) -> Iterable[str]:  # type: ignore[override]
        """Get the keys in the order they are added

        Returns:
            The keys (untransformed)
        """
        return (key for key in cast(list[str], self.__diot__["orderedkeys"]))

    def __iter__(self) -> Iterator[str]:  # type: ignore[override]
        return iter(self.keys())

    def values(self) -> Iterable[Any]:  # type: ignore[override]
        """Get the values in the order they are added

        Returns:
            The values of the object
        """
        return (self[key] for key in cast(list[str], self.__diot__["orderedkeys"]))

    def __delitem__(self, name: str) -> None:
        super().__delitem__(name)
        name = self.__diot__["keymaps"].get(name, name)
        del self.__diot__["orderedkeys"][
            self.__diot__["orderedkeys"].index(name)
        ]

    __delattr__ = __delitem__

    def pop(self, name: str, *value: Any) -> Any:
        ret = super().pop(name, *value)
        name = self.__diot__["keymaps"].get(name, name)
        if name in self.__diot__["orderedkeys"]:
            del self.__diot__["orderedkeys"][
                self.__diot__["orderedkeys"].index(name)
            ]
        return ret

    def __reversed__(self) -> Iterator[str]:  # type: ignore[override]
        return reversed(cast(list[str], self.__diot__["orderedkeys"]))

    def clear(self) -> None:
        super().clear()
        del self.__diot__["orderedkeys"][:]

    def copy(self) -> OrderedDiot:
        out = self.__class__(super().copy())
        out.__diot__["orderedkeys"] = self.__diot__["orderedkeys"][:]
        return out
