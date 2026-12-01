"""Vertical spacing between consecutive blocks.

Every block renders as a tight box: it starts in vertical mode, ends with
``\\par`` (added by ``slides/layout.tex.j2``) and carries no space of its own
above or below. All space between two blocks comes from :func:`block_gap`,
which only ever looks at the two blocks meeting at that boundary - there is no
page-level state.

The default implementation is a lookup in ``theme.spacing``, keyed by block
type; because the arguments are the blocks themselves, a rule that needs more
than the type (say, a list's length) can be added here without changing any
caller.
"""

from typing import Optional

from .models import Block
from .theme import Theme, default_theme


def block_gap(before: Block, after: Block, theme: Optional[Theme] = None) -> str:
    """The vertical gap (a LaTeX length) between ``before`` and ``after``.

    Lookup order in ``theme.spacing.gaps``: the exact ``(before, after)``
    pair, then ``(before, "*")``, then ``("*", after)``, then
    ``theme.spacing.default``.
    """
    spacing = (theme or default_theme()).spacing
    first, second = before.type.value, after.type.value
    for key_before, key_after in (
        (first, second),
        (first, "*"),
        ("*", second),
    ):
        gap = spacing.gaps.get(key_before, {}).get(key_after)
        if gap is not None:
            return gap
    return spacing.default
