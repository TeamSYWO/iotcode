"""Beslutningerne for faldsensoren, uden noget hardware.

main.py bruger funktionerne herfra. Da intet her bruger machine eller
_thread, kan pytest køre dem på en almindelig PC (test_logic.py).
"""


def average(numbers):
    """Gennemsnittet af en liste tal."""
    return sum(numbers) / len(numbers)


def pressure_change(before, after):
    """Hvor meget trykket har ændret sig i Pa (efter minus før).

    Giver None hvis en af listerne er tom (ingen målinger endnu).
    """
    if len(before) == 0 or len(after) == 0:
        return None
    return average(after) - average(before)


def is_fall(change, limit):
    """True hvis trykket er steget mere end limit Pa.

    Lavere højde giver højere tryk, så en stigning betyder at sensoren er
    kommet ned. None (ingen målinger) er aldrig et fald.
    """
    if change is None:
        return False
    return change > limit