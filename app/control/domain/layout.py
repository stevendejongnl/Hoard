"""The layout of the Control page: which cards show, in what order, and how many columns each one spans."""

CARD_KEYS = (
    "camera",
    "move",
    "temperatures",
    "extruder",
    "tuning",
    "bed_mesh",
    "calibration",
    "macros",
    "console",
)
DEVICES = ("desktop", "phone")
MAX_SPAN = 3


def find_repeated(keys: list[str]) -> bool:
    return len(set(keys)) != len(keys)


def find_unknown(keys: list[str]) -> list[str]:
    return [key for key in keys if key not in CARD_KEYS]


def find_layout_problem(order: list[str], spans: dict[str, int], hidden: list[str]) -> str | None:
    """What is wrong with a layout, or None when it makes sense. Cards missing from `order` go last."""
    unknown = find_unknown([*order, *spans, *hidden])
    if unknown:
        return f"Unknown card: {unknown[0]}"
    if find_repeated(order) or find_repeated(hidden):
        return "A card is named twice"
    if set(order) & set(hidden):
        return "A card cannot be both shown and hidden"
    if any(not 1 <= span <= MAX_SPAN for span in spans.values()):
        return f"A card spans 1 to {MAX_SPAN} columns"
    return None
