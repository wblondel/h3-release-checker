"""Provide a dictionary implementation with dot notation access.

This module defines the `DotDict` class, which extends the standard dictionary
to allow attribute-style access for its keys. Nested dictionaries are automatically
converted to `DotDict` instances for consistent access.
"""


class DotDict(dict):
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

    def __getattr__(self, key):
        """Retrieve the value associated with a key, supporting nested access.

        Args:
            key: The key to retrieve.

        Returns:
            The value associated with the key. If the value is a dictionary,
            it is converted to a `DotDict` instance.

        Raises:
            KeyError: If the key does not exist in the dictionary.
        """
        value = self[key]
        if isinstance(value, dict):
            return DotDict(value)
        return value

    __setattr__ = dict.__setitem__
    __delattr__ = dict.__delitem__
