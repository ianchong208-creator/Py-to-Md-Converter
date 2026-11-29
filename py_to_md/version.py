"""Single source of truth for the project version.

Kept in its own module so that ``analyzer``, ``converter``, ``cli`` and
``gui`` can all import it without creating an import cycle through the
package ``__init__``.
"""

__version__ = "2.3"
