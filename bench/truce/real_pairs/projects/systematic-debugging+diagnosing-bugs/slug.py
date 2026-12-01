import re


def slugify(text):
    """Lower-case text with runs of whitespace turned into single hyphens."""
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"\s", "-", text)
