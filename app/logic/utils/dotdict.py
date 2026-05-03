"""Provide a dictionary implementation with dot notation access.

This module defines the `DotDict` class, which extends the standard dictionary
to allow attribute-style access for its keys. Nested dictionaries are automatically
converted to `DotDict` instances for consistent access.
"""

from collections import UserDict
from typing import Any


class DotDict(UserDict):
    """A dictionary that supports dot notation access to nested dictionaries.

    This class extends the built-in `dict` to allow accessing dictionary keys
    as attributes. Nested dictionaries are automatically wrapped as `DotDict`
    instances, enabling seamless attribute-style access.

    Example:
        >>> data = DotDict({'key': 'value', 'nested': {'subkey': 'subvalue'}})
        >>> data.key
        'value'
        >>> data.nested.subkey
        'subvalue'
    """

    def __getattr__(self, key: str) -> Any:
        """Retrieve the value associated with a key, supporting nested access.

        Args:
            key: The key to retrieve.

        Returns:
            The value associated with the key. If the value is a dictionary,
            it is converted to a `DotDict` instance.

        Raises:
            AttributeError: If the key does not exist in the dictionary.
        """
        # UserDict stores the actual dictionary in self.data
        if key not in self.data:
            msg = f"'DotDict' object has no attribute '{key}'"
            raise AttributeError(msg)

        value = self.data[key]
        if isinstance(value, dict):
            return DotDict(value)
        return value

    def __setattr__(self, key: str, value: Any) -> None:
        """Set the value associated with a key."""
        if key == "data":
            # Allow setting the internal 'data' attribute of UserDict
            super().__setattr__(key, value)
        else:
            self.data[key] = value

    def __delattr__(self, key: str) -> None:
        """Delete the value associated with a key.

        Raises:
            AttributeError: If the key does not exist in the dictionary.
        """
        try:
            del self.data[key]
        except KeyError as e:
            msg = f"'DotDict' object has no attribute '{key}'"
            raise AttributeError(msg) from e
