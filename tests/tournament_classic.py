"""Classic reference from the mansion save to the level 65 wall in Other World."""

from campaign import check


def classic_training(t):
    """Play the stock opening course and earn the remaining XP by walking back."""
    from tournament import duel, fight, free, grounds, move, room, second, third, until

    check(t.state["area"] == [1, 10, 1] and t.state["current"] == 0
          and free(t.state) and t.state["player"][6:8] == [60, 2200],
          f"Expected Classic Goku after the first mansion save in {t.directory}")
    grounds(t)
    fight(t)
    second(t)
    third(t)
    duel(t)
    check(t.state["area"] == [1, 15, 1] and 10 in t.state["flags"] and t.state["player"][6:8] == [62, 4625],
          f"Classic duel did not yield the expected 9 regular wins and 1 duel in {t.directory}")

    # The duel stays complete. Each ordinary visit to 1-14 repopulates
    # the field with four trainees paying 225 XP apiece in Classic.
    for expected_xp in (5525, 6425, 7325):
        move(t, 1, 130)
        room(t, 14, "L")
        until(t, "regain control on the training field", free, 180)
        check([enemy[1] for enemy in t.state["enemies"]] == [86] * 4,
              f"Missing Classic trainees before {expected_xp} XP in {t.directory}")
        fight(t)
        check(t.state["player"][7] == expected_xp,
              f"Expected {expected_xp} XP after clearing 1-14 in {t.directory}")
        move(t, 1, 214)
        room(t, 15, "R")
        until(t, "return to the cleared duel room", free, 180)
        check(10 in t.state["flags"] and not t.state["enemies"],
              f"Classic duel reset on return in {t.directory}")

    move(t, 1, 130)
    check(t.state["area"] == [1, 15, 1] and free(t.state) and t.state["current"] == 0
          and abs(t.state["player"][1] - 130) <= 2 and t.state["player"][6:8] == [65, 7325]
          and 10 in t.state["flags"] and 157 not in t.state["flags"],
          f"Classic Goku did not reach the level 65 approach in {t.directory}")
