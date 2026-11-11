"""The decisions for the fall detector, without any hardware.

main.py calls these functions. Because nothing here uses machine or
_thread, pytest can run them on a normal PC.
"""


def average(numbers):
    """Return the average of a list of numbers."""
    return sum(numbers) / len(numbers)


def pressure_change(before, after):
    """Return how much the pressure changed in Pa (after minus before).

    Returns None if one of the lists is empty (no measurements yet).
    """
    if len(before) == 0 or len(after) == 0:
        return None
    return average(after) - average(before)


def is_fall(change, limit):
    """Return True if the pressure rose by more than limit Pa.

    Lower height means higher pressure, so a rise means the band went down.
    """
    if change is None:
        return False
    return change > limit