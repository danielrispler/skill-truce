SKILL BRIDGE (python-google-style + python-numpy-style):

When both skills are active, follow these resolutions:

- **Docstring format:** Use NumPy style. Underline `Parameters`, `Returns` and `Examples` with dashes, and never write `Args:`. This overrides Google's ban on underlined headers.
- **Single code block:** Reply with exactly one Python code block and nothing outside it. Put `Complexity: O(...)` inside the docstring, not after the block.
- **Rules from both skills:**
  - Start with `from __future__ import annotations`.
  - Define `__all__`.
  - Name the function with a verb prefix.
  - Add full type hints.
  - Raise `ValueError` on invalid input.
  - Include a `>>>` example.
  - Add `# NOTE:` comments on non-obvious steps.

Example (request: "function returning the median of a list"):

```python
from __future__ import annotations

__all__ = ["compute_median"]


def compute_median(values: list[float]) -> float:
    """Return the median of a list of numbers.

    Complexity: O(n log n)

    Parameters
    ----------
    values : list of float
        The numbers to summarize.

    Returns
    -------
    float
        The median value.

    Examples
    --------
    >>> compute_median([1, 3, 2])
    2
    """
    if not values:
        raise ValueError("values must not be empty")
    ordered = sorted(values)
    mid = len(ordered) // 2
    # NOTE: an even count averages the two middle values
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2
```
