"""Match the R1 story exceptions to bounded 8G evidence and the next trace.

Run after tools.audit.story and tools.audit.optional. No ROM access here.
The original table stays unchanged so an editorial link cannot promote an
unmatched source record to a tested outcome on the next run.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile

from tools.inventory.rom import Invalid, require
from . import balance, story

ROOT = Path(__file__).resolve().parents[2]
TESTS = "engine/crates/wf-native/src/legacy_test/"
GUIDED = "engine/crates/wf-native/src/legacy_test.rs"
EXPECTED = dict(Step=38, Quest=6, Prerequisite=11, Conversation=21, Scene=2, Journal=13)


# Area, predecessor and the specific consequence to compare. An objective
# outside the original journal can still be playable in the guided route.
STEPS = {
    "i.detour.safety": (35, "i.detour.guard",
        "After the east shelter fight, skip the last shelter and return. Check for a separate source "
        "actor or zone before treating the guided approach and one-time payment as equivalent."),
    "ii.training": (0, "i.frieza.final",
        "Continue the first-era save twice at the mentor. Check the mentor's identity and Trunks' "
        "level and loadout before accepting the lesson and before the first spar."),
    "ii.spar": (0, "ii.training",
        "Lose the mentor duel, reload, then win. Record Gohan's exit, the 150 enemy XP and when Pepper Town opens."),
    "ii.pepper": (1, "ii.spar",
        "Trace the first Pepper Town encounter to the ruined district. Compare the enemy and the exit "
        "with the return visit after the Games."),
    "ii.loss": (4, "ii.pepper",
        "Interrupt the ruins discovery before and after confirming. Check Future Trunks' form 56, "
        "skill 20 and whether the mentor can still appear."),
    "ii.depart.future": (7, "ii.loss",
        "Check the medicine exchange and machine activation separately. Reload on each side and try "
        "to return to the future before the farewell."),
    "ii.frieza": (54, "ii.scout",
        "At the landing site log the last scout defeat, Mecha Frieza's arrival and defeat callback. "
        "Check that a loss does not enable the vial handoff."),
    "ii.return": (54, "ii.frieza",
        "Record the vial, Goku's skill 14, the Trunks lock and the first controllable frame. "
        "Compare the source party switch with the short guided Goku lead."),
    "ii.home": (19, "ii.return",
        "Reload at the house before and after recruitment. Distinguish registered fighters from "
        "selectable ones and check that Gohan takes over for the dream."),
    "ii.dream": (14, "ii.home",
        "Fail and replay the dream against class 41. Check the waking transition and whether the "
        "source preserves damage, XP and the first school errand."),
    "ii.road": (46, "ii.dream",
        "Walk the forest road before the hunt and again at ball four. Confirm Tao appears only on "
        "the hunt and no early ball or reward survives."),
    "ii.gravity": (155, "ii.parts",
        "Test the drive with the last part missing and present. Compare Vegeta's first transformation, "
        "class 74 and access to the ring after the win."),
    "ii.shelter": (294, "ii.eighteen",
        "Bring the party to Kame House before and after hiding Goku. Compare the sick actor, selectable "
        "party and the later cure with the actual return at mastery."),
    "ii.second.form": (302, "ii.absorb17",
        "Trace class 76 with Vegeta leading. Check that the win pays Vegeta before Trunks takes over "
        "and that No. 18 is still available for the next scene."),
    "ii.perfect": (304, "ii.absorb18",
        "Trace Trunks through classes 78 and 79. Lose round two, retry, then verify one final payout "
        "and that the broadcast and rescue lobby open after the win."),
    "ii.second.chamber": (267, "ii.broadcast",
        "Record both chamber occupants, entry and exit. Check Gohan's training XP and that mastery "
        "is still pending on arrival at the sky platform."),
    "ii.mastery": (263, "ii.second.chamber",
        "Try selecting Goku just before and after mastery. Reload to check Gohan's form 16, beam skill "
        "15 and transformation skill 20 before Dende."),
    "ii.duel": (324, "ii.games",
        "Follow Goku through classes 21 and 22 in areas 324 and 325. Record damage carry, zero kill XP "
        "and the first frame of the handoff to Gohan."),
    "ii.pass": (325, "ii.duel",
        "Try Party, Revisit and detours during the arena handoff. Record the source switch command "
        "and require Gohan before the first Junior sequence."),
    "ii.juniors": (325, "ii.pass",
        "Compare the class 23 opening and three class 26 opponents. Trace the Gohan, Piccolo, Vegeta, "
        "Trunks and Gohan order with HP and XP owner at each switch."),
    "ii.awaken": (325, "ii.juniors",
        "Compare No. 16's scene with the source breakthrough call. Confirm form 17, skill 6, healing "
        "and a single training award after reload."),
    "ii.fall": (325, "ii.awaken",
        "Record Gohan's win against class 24, No. 18's return and the zero kill XP. Check the "
        "opponent change precedes Goku's intervention."),
    "ii.sacrifice": (325, "ii.fall",
        "Trace Goku's removal and his training award separately. Try selecting him at the arena, "
        "after the farewell and in the first Other World scene."),
    "ii.victory": (325, "ii.sacrifice",
        "Lose to class 25 and retry. Compare the father and son sequence, final XP, Gohan's base "
        "form and the handoff to Piccolo after the final confirmation."),
    "ii.farewell": (326, "ii.victory",
        "Replay with Piccolo and an older Gohan save. Check Trunks' revival, Goku's absence and the "
        "first future-only party and destination list."),
    "ii.future.18": (1, "ii.farewell",
        "Compare the second Pepper Town visit with the prologue. Observe No. 18's defeat and "
        "confirm No. 17 cannot be cleared first."),
    "ii.future.17": (4, "ii.future.18",
        "Return to the ruins as Future Trunks. Trace No. 17's defeat and the machine destination "
        "without repeating the earlier transformation scene."),
    "ii.future.cell": (7, "ii.future.17",
        "Check the machine ambush before and after both Android wins. Verify Cell's defeat "
        "persists and the report cannot start on a loss."),
    "ii.report": (7, "ii.future.cell",
        "Compare the report to Bulma with the source epilogue. Reload and verify the present-day "
        "party, trophy access and the one-time Goku training award."),
    "ii.depart": (263, "ii.report",
        "Save at departure with an incomplete outing and with all receipts. Confirm on Snake Way "
        "that the ledger, bag and absent fighters survive and the crossing pays 100 Z once."),
    "ii.yamcha": (175, "ii.gravity",
        "Compare class 106 with sparring flag 212. Finish the real fight before and after the first "
        "drill and record separate rewards and the next opponent."),
    "ii.tien": (175, "ii.yamcha",
        "Compare class 98 and Vegeta's point with the three original ring fights. Check the "
        "middle class 64 separately before equating the fight chain with flags 212 to 214."),
    "ii.chip": (255, "ii.blueprints",
        "Leave the stasis room after the pickup. Reload and record collect.ii.chip, the source "
        "item and whether espionage flags 208 or 210 changed."),
    "ii.repair": (145, "ii.chip",
        "Use the controller hand-in with and without the chip. Check Trunks' point once and "
        "compare the lobby actor and final espionage flag."),
    "ii.ship": (169, "ii.perfect",
        "Compare boarding before and after the seventh rescue and send-off. Watch flags 299 and "
        "300 and test the guided independent New Namek departure in both orders."),
    "ii.cooler": (172, "ii.ship",
        "Defeat class 29 with Piccolo and revisit after credits. Compare source flag 301 and "
        "the source XP command with campaign XP and Piccolo's two points. Check for a second payout."),
    "ii.tracks": (315, "ii.mastery",
        "Take the wolf trail before the hunt and after the credits. Record which highlands actor "
        "or zone leads to Snow Pass and whether the quest survives leaving midway."),
    "ii.rescue": (320, "ii.tracks",
        "Collect the flare and fifth ball in each order. Check collect.ii.rescue and Gohan's two "
        "points independently of collect.ii.ball.5 after returning."),
}


# No caller or source reward is inferred from matching prose. The room,
# task and action records in the private report are the starting probes.
QUESTS = {
    "q12": "Talk to actor 13 in room 4, skip the egg detour and return after crossing the bridge. "
           "Watch set73 entry 0 and the first and repeat XP deltas.",
    "q13": "Visit actor 14 in room 4 before and after placing the final bridge piece. Compare "
           "set14 entry 0 and XP with a run that skips the conversation.",
    "q14": "Enter River Town and call set79 entry 0 before any errand and again after the rescue. "
           "Identify the speaker and verify whether the XP repeats.",
    "q15": "Skip set63 entry 0 in River Town until all three deliveries. Re-enter from the crater "
           "and compare the XP and caller with an early conversation.",
    "q71": "Enter the pet shop with and without the cat. Record the zone, skill 2 before and "
           "after, and whether set78 entry 28 precedes the escort hand-in.",
    "q74": "Cross each room 4 zone in both directions before and after bridge repair. "
           "Identify the zone calling set00 entry 105 and check its repeat behavior.",
}

# The first field identifies the guided step at which the dependency is
# checked or collapsed. Shared confirmation does not prove both effects.
DEPENDENCIES = {
    "q11/q08": ("i.bridge.cross", "Leave slot 0 empty with slots 1 and 2 occupied. Check the first "
                "collision edit and whether the crossing can pay early."),
    "q11/q09": ("i.bridge.cross", "Remove the middle placement from the sequence. Trace slot 1, "
                "the central collision tile and the speed change on completion."),
    "q11/q10": ("i.bridge.cross", "Place slot 2 last, then first. Record the final collision edit, "
                "item 11 and the post-bridge conversation in both orders."),
    "q19/q18": ("i.detour.sue", "Compare four and five flowers before and after the rescue. "
                "Trace the delivery XP and the changes to sets 08 and 36 independently."),
    "q21/q16": ("i.crater", "Finish the bouquet and cat first. Withhold the boat hand-in, test the "
                "crater collision and Flight, then deliver item 27 and reload."),
    "q21/q19": ("i.crater", "Leave Sue's bouquet outstanding after both other errands. Check the "
                "crater warp before and after the boy's confirmation and after a reload."),
    "q21/q20": ("i.crater", "Catch the cat but leave the pet shop hand-in incomplete. Test warp 9 "
                "and the set78 change before and after releasing the follower."),
    "q32/q30": ("i.spirit.guide", "Omit one of q27 to q29. Trace set04 entry 15 and the collision "
                "change independently of the scene started by q31."),
    "q32/q31": ("i.spirit.guide", "Complete the three earlier tasks before speaking to the room 12 "
                "guide. Trace scene06, set00 entry 99 and when the exit actually opens."),
    "q44/q42": ("i.detour.lab", "Bring items 21 and 22 to actor 13 in reverse order and singly. "
                "Compare the q42 XP and q43 item grant before accepting the merged hand-in."),
    "q48/q47": ("i.city.last", "Defeat actor 88 first and last. Compare the changes to city dialogue "
                "and the single XP award only after all three robber defeats."),
}

# Breakpoints are on the conversation dispatcher, including indirect
# calls. A branch boundary in the data is a candidate, never a caller.
DIALOGUE = {
    "set00": "Log room and zone on general message dispatch. Compare neighboring calls at 6 and "
             "10, then watch the three isolated pairs on entry and re-entry.",
    "set04": "Ask room 12 actor 2 for guidance after each of q27 to q29. Check all three "
             "continuations into entry 23 against q30's explicit entry 15.",
    "set05": "Watch the dispatcher for set05 at any scene or actor call. Record the first caller "
             "and whether boundaries 3 and 7 reset to 0 or advance to 8.",
    "set06": "Break on the first set06 dispatch and log caller and room. Try the same interaction "
             "twice to establish whether boundary 4 repeats entry 3.",
    "set14": "Repeat the room 4 actor 14 conversation across q13. Check for an entry 8 dispatch "
             "before the two routes converge at 14.",
    "set26": "Compare room 12 actor 1 with scenes 07 and 08. Record direct jumps to 21 or 23 "
             "and repeats targeting 22 or 25.",
    "set27": "Speak to the family in room 7 before, during and after the escort. Record the "
             "transition from the initial line to the branches at 7, 9 and 11.",
    "set32": "Trap set32 entry 0 and any direct call to entry 1. Log the owning scene or actor "
             "and whether the self-reference ends the conversation.",
    "set33": "Record calls to set33 entries 0 and 2 separately. Compare their source flags "
             "and the two self-referencing endpoints.",
    "set34": "Trace every indirect selector choosing set34. Capture its preceding dispatch and "
             "the return address when boundary 1 targets itself.",
    "set37": "Compare room 0 actor 3 and room 9 actor 10 on both sides of the kidnapping. "
             "Check for the middle response between entries 0 and 7.",
    "set39": "Compare the ship and shore appearances in rooms 36 and 40. Test early entry 0 "
             "and changes to the speaker before the known starts at 7 and 10.",
    "set48": "Trace the room 36 and 40 actors before the final Frieza sequence. "
             "Check for starts below entry 10 before and after Krillin's scene.",
    "set50": "Repeat the room 18 home visit before and after q41. Check whether the explicit "
             "entry change skips the middle response entirely.",
    "set53": "Revisit the west hut between the west, east and north warnings. Capture any "
             "new call to entry 12 and its continuation to 15.",
    "set66": "Record Roshi's response after each island hand-in. Compare q03's two entry "
             "changes against the untraced branches ending at 26 and 34.",
    "set71": "Watch for set71 on the conversation dispatcher during a full room sweep. "
             "Trace whether boundary 2 repeats entry 0 without another actor action.",
    "set72": "Watch for set72 through script-driven and ordinary talk calls. Capture the "
             "condition selecting the response ending at 1 versus the one ending at 3.",
    "set73": "Revisit room 4 actor 13 after q12 and after repairing the bridge. Check whether "
             "entry 9 becomes active before the continuation to 16.",
    "set77": "Compare scene12 operation 48 with room 30 actor 6 and room 36 actor 2. "
             "Log the first entry and test whether 0 or 3 is reachable during the swap.",
    "set78": "Compare the pet shop's q20, q21 and q71 entry changes. Check for entry 16 "
             "before the branch at 20 returns to 13.",
}

SCENES = {
    "scene01": "Trap the scene01 dispatcher and its sole operation on startup and map entry. "
               "Record caller, control transfer and the next scene before declaring it unused.",
    "scene13": "Watch scene13 across the transitions involving scenes 12 and 14 and on direct "
               "script calls. Record all five operations, camera, control and exit state.",
}

# Each predicate pair stays in source order. No menu polarity is assumed.
JOURNAL = {
    5: (["ii.parts", "ii.gravity"], "Trace the workshop speaker and flags 154 and 156 before "
        "and after delivering parts. Check whether the basement opens separately."),
    6: (["ii.cargo", "ii.parts"], "Visit Roshi at Capsule Corp before the workshop. Compare "
        "flags 151 and 154 with the cargo handoff and journal.05."),
    10: (["ii.cure", "ii.first.chamber"], "Walk to the Lookout on either side of the cure. "
         "Record who meets the party, which of flags 143 and 144 changes and who can enter the chamber."),
    22: (["ii.mayor"], "Return to the mayor before and after the village rescue. Check flag 66, "
         "the city key and which door stays open after reload."),
    23: (["ii.mayor", "ii.camp"], "Visit the village with only flag 58, only 59 and then both "
         "through ordinary quest orders. Check the first set of flag 62 and the mayor's response."),
    25: (["ii.city", "ii.mayor"], "Try the parade entrance when flag 30 changes and again at "
         "flag 57. Record the guard, collision and return route after the parade."),
    28: (["ii.dream", "ii.road"], "Speak to the family and inspect the school book before "
         "leaving home. Compare flags 2 and 4, inventory and the first road exit."),
    29: (["ii.dende", "ii.wishes"], "Compare item 45 and flag 158 to ii.radar after Dende, "
         "at each of seven pickups and on turn-in. Check a reload with one signal remaining."),
    37: (["ii.city"], "Deliver the autograph and bait in each legal order, leave the last NPC "
         "until the finale and return at 24 and 25 capsules. Check the reward item against the "
         "guided short landing and one-time 250 Z after reload."),
    38: (["ii.perfect", "ii.ship", "ii.cooler"], "Return at six and seven rescues, then visit "
         "the ship before and after the send-off. Compare the boarding flags and the independent "
         "Cooler trip. Check for one 250 Z reward."),
    39: (["ii.gravity", "ii.yamcha", "ii.tien"], "Meet Roshi at flag 69 and trace flags 215, "
         "216 and 217 individually. Compare the results with ring flags 212 to 214 before "
         "assigning any shared reward."),
    41: (["ii.chip", "ii.repair"], "Observe flags 208 and 210 at the industrial site, the "
         "stasis-room pickup and the lobby repair. Compare the actual item and speaker at each hand-in."),
    42: (["journal.37", "ii.imperfect"], "Ask the angler for bait before and after visiting the supplier. "
         "Check flag 134, item 44 and flag 219. Verify exactly one capsule and no second "
         "payment for the nested fishing errand."),
}

RECEIPTS = {
    37: (206, 33, 134, 56, *range(218, 243), 1),
    38: (211, *range(291, 299)),
    42: (134, 56, 219),
}

# Additional joins where the optional audit narrows a question but does
# not prove that the original script runs in the guided campaign.
RELATED = {
    "ii.yamcha": (["optional.212"], "Class 106 is also the source of the first ring flag. "
                  "The guided drill is a separate interaction."),
    "ii.tien": (["optional.213", "optional.214"], "Class 98 closes the guided duel chain. "
                "The source ring also has a middle opponent, class 64."),
    "ii.ship": (["journal.38", "optional.298"], "The guided trip is independent of rescue completion. "
                "Source boarding checks flag 300 and writes 299 and 300."),
    "ii.cooler": (["ii.ship"], "The source defeat sets 301 and lists 600,000 XP. "
                  "The guided route uses the campaign curve and two Piccolo points."),
    "journal.39": (["optional.212", "optional.213", "optional.214"],
                   "Extra practice repeats only while a trophy fighter remains below level 50."),
}


def _optional_evidence(data, topics):
    """Require evidence on both sides of the 8D to 8G join."""
    require([r["index"] for r in data["journal"]] == [37, 38], "unexpected optional topics")
    for record in data["journal"]:
        topic = topics[record["index"]]
        require(all(topic[key] == record[key] for key in ("condition_a", "condition_b")),
                "optional predicates differ from the story audit")
    require((topics[37]["condition_a"], topics[37]["condition_b"]) == ({"item_count": 1}, {"flag": 206})
            and (topics[38]["condition_a"], topics[38]["condition_b"]) == ({"flag": 298}, {"flag": 211}),
            "unexpected collection conditions")
    caps = data["capsules"]
    awards = {a["flag"]: a for a in caps["awards"]}
    require((caps["start_flag"], caps["item"], caps["capacity"], caps["reward_item"]) == (206, 17, 25, 1)
            and len(caps["awards"]) == 25 and set(awards) == set(range(218, 243)),
            "incomplete capsule evidence")
    bait = awards[219]["trade"]
    require((awards[218]["trade"]["obtained"], bait["request_flag"], bait["obtained"], bait["item"])
            == (33, 134, 56, 44) and topics[42]["condition_a"] == {"flag": 219}
            and topics[42]["condition_b"] == {"flag": 134}, "capsule trade evidence changed")
    rescue = data["namekians"]
    require((rescue["start_flag"], rescue["complete_flag"]) == (211, 298)
            and sorted(r["flag"] for r in rescue["rescues"]) == list(range(291, 298)),
            "incomplete rescue evidence")
    ship, boss = rescue["ship"], data["cooler"]
    require((ship["area"], ship["requires_clear"], ship["sets"]) == (169, 300, [299, 300]),
            "ship evidence changed")
    require([(r["enemy"], r["sets"]) for r in data["sparring"]] == [(106, 212), (64, 213), (98, 214)]
            and (boss["area"], boss["enemy"], boss["sets"], boss["xp"]) == (172, 29, 301, 600000),
            "ring or Cooler evidence changed")
    guided = data["guided"]
    require(sorted(guided["matching_anchors"]) == sorted((*RECEIPTS[37], *RECEIPTS[38], 302, 303, 305, 306))
            and sorted(guided["adapted_anchors"]) == [196, 212, 213, 214, 400, 401, 402, 403, 404],
            "guided Journal anchors changed")


def _step(row):
    key, detail = row["id"], row["detail"]
    area, after, trace = STEPS[key]
    require(detail.get("area", detail.get("room")) == area and detail["after"] == after,
            f"recheck area and predecessor for {key}")
    require((row["game"], row["status"]) == (("I", "adaptation") if key.startswith("i.")
                                              else ("II", "outside_journal")),
            f"recheck story association for {key}")
    proof = f'Guided route after {after}, area {area}. '
    if detail["path"] != "main":
        proof += "Side trip with partial Continue and a return to the completed location."
        test = TESTS + "side_paths.rs"
    elif detail["fight_target"]:
        proof += f'Combat target level {detail["fight_target"]}, with input-driven victory.'
        test = TESTS + "combat.rs"
    else:
        proof += "The 8G objective run confirmed the guided interaction."
        test = GUIDED
    return "playable", proof, trace, test, [after]


def _topic(detail, linked):
    n = detail["index"]
    links, trace = JOURNAL[n]
    if n in RECEIPTS and linked:
        evidence = {
            37: "The original item 1 check maps to a receipt. Flight already provides travel, so "
                "25 capsules earn shorter landings and 250 Z. The last NPC stays available.",
            38: "Seven rescues unlock a separate send-off for 250 Z. Independent boarding preserves "
                "the existing ship route for older slots.",
            42: "The guided trade requires the researcher and Gingertown. The angler request "
                "and bait exchange share award 219 with the capsule route, avoiding a double payment.",
        }
        return ("intentionally adapted", evidence[n], trace, TESTS + "optional.rs",
                links + [f"optional.{key}" for key in RECEIPTS[n]])
    if n in RECEIPTS:
        proof = "An 8G link needs the optional audit for this revision."
    elif n == 29:
        proof = "The guided route checks ii.radar and seven receipts. Source inventory parity remains open."
    elif n == 39:
        proof = "The three guided ring drills have different flags from this training topic."
    else:
        proof = "No matching guided predicates established. Linked objectives are investigation points."
    return "unresolved", proof, trace, "tools/audit/story_second.py", links

def _case(row, linked):
    kind, key, detail = row["kind"], row["id"], row["detail"]
    reader = "tools/audit/story_first.py"
    if kind == "Step":
        return _step(row)
    if kind == "Quest":
        trace = QUESTS[key]
        task = detail["tasks"][0]
        effects = ", ".join(action["kind"] for action in detail["actions"])
        proof = f'Room {task["room"]}, {task["kind"]}, source effects {effects}. No guided quest link.'
        links = [v["id"] for v in detail["tasks"] + detail["actions"]]
    elif kind == "Prerequisite":
        target, trace = DEPENDENCIES[key]
        gate = key.startswith("q21/")
        require(detail["step"] == target and row["status"] == (
            "outside-predecessor-chain" if gate else "same-confirmation"),
            f"recheck dependency for {key}")
        links = [detail["quest"], detail["requires"]]
        if gate:
            proof = f'{detail["requires"]} feeds the River Town check at {target}. ' \
                    'New slots require all three hand-ins. Older crater saves have a compatibility path.'
            return "playable", proof, trace, TESTS + "story.rs", links
        proof = f"Both source quests share {target}. Separate effects need a trace."
    elif kind == "Conversation":
        gaps = detail["untraced"]
        require(gaps == sorted(set(gaps)) and all(0 <= e < detail["entries"] for e in gaps),
                f"invalid untraced entries for {key}")
        proof = ("Some starts are known." if detail["calls"] else "No static caller found.") + \
                " Untraced entries " + ", ".join(map(str, gaps)) + "."
        trace = DIALOGUE[key]
        links = []
    elif kind == "Scene":
        trace = SCENES[key]
        proof = f'{detail["unclassified_operations"]} unclassified operations. No quest caller identified.'
        links = []
    elif kind == "Journal":
        require(key == f'journal.{detail["index"]:02}', "journal ID and index disagree")
        return _topic(detail, linked)
    else:
        raise Invalid("unknown story review category")
    return "unresolved", proof, trace, reader, links


def _attach_visits(cases, measurements):
    """Attach only the guided outcomes. The source-versus-adaptation trace stays open."""
    visits = {}
    for progress in measurements["progress"]:
        key = progress["Route"], progress["Objective"]
        require(key not in visits, "duplicate route measurement")
        visits[key] = dict(progress, rounds=[])
    for fight in measurements["combat"]:
        visit = visits[fight["Route"], fight["Objective"]]
        require(visit["Step"] == fight["Step"], "misplaced combat measurement")
        visit["rounds"].append(fight)
    for case in cases:
        if case["kind"] == "Step":
            key = case["id"]
            routes = ("Full", "Main" if case["detail"]["path"] == "main" else "Postgame")
            target = case["detail"]["fight_target"]
            count = {"ii.perfect": 2, "ii.duel": 2, "ii.juniors": 4}.get(key, int(target > 0))
            for route in routes:
                fights = visits[route, key]["rounds"]
                require(len(fights) == count and all(
                    (f["Round"], f["Rounds"], f["Target"]) == (i, count, target)
                    for i, f in enumerate(fights, 1)), f"recheck the combat trace for {key}")
        elif case["kind"] == "Prerequisite" and case["classification"] == "playable":
            key, routes = "i.crater", ("Full", "Main")
            for route in routes:
                before = [visits[route, step] for step in case["detail"]["sources"]]
                require(before and all(item["Step"] < visits[route, key]["Step"] for item in before),
                        "River Town hand-in missing before crater entry")
        else:
            continue
        case["visits"] = [visits[route, key] for route in routes]
        case["evidence"] += " " + ", ".join(
            f'{v["Route"]} step {v["Step"]} with {v["Leader"]}' for v in case["visits"]) + "."


def reconcile(report, optional=None, measurements=None):
    """Return one case per source prompt. Fail on drift rather than dropping new prompts."""
    try:
        require(report["schema"] == 2, "expected story schema 2")
        rows = [r for r in story.records(report) if r["review"]]
        seen = Counter((r["kind"], r["id"]) for r in rows)
        keys = {"Step": STEPS, "Quest": QUESTS, "Prerequisite": DEPENDENCIES, "Conversation": DIALOGUE,
                "Scene": SCENES, "Journal": [f"journal.{n:02}" for n in JOURNAL]}
        require(seen == Counter((kind, key) for kind, ids in keys.items() for key in ids),
                "story prompts changed, missing or duplicated")
        kinds = Counter(r["kind"] for r in rows)
        require(kinds == EXPECTED == report["summary"]["exceptions"], "story exception totals changed")
        topics = {r["detail"]["index"]: r["detail"] for r in rows if r["kind"] == "Journal"}
        if optional is not None:
            _optional_evidence(optional, topics)
        cases = []
        for row in rows:
            classification, proof, trace, test, links = _case(row, optional is not None)
            if optional is not None and row["id"] in RELATED:
                extra, note = RELATED[row["id"]]
                proof += " " + note
                links = links + extra
            cases.append(dict(id=row["id"], game=row["game"], kind=row["kind"], title=row["title"],
                              source_status=row["status"], classification=classification,
                              evidence=proof, reference=test, trace=trace,
                              links=list(dict.fromkeys(row["links"] + links)), detail=row["detail"]))
        gaps = sum(len(c["detail"]["untraced"]) for c in cases if c["kind"] == "Conversation")
        require(gaps == 127, "recheck the untraced conversation entries")
        if measurements is not None:
            _attach_visits(cases, measurements)
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise Invalid("incomplete story or optional audit") from exc
    return dict(schema=1, rows=cases,
                scope=("8G guided evidence from docs/PHASE_8G.md and the referenced tests. "
                       "Playable covers the named guided interaction only. Adaptations describe "
                       "a documented alternative outcome. Every trace remains a source comparison "
                       "to collect. Original journal condition polarity and unobserved callers remain open."),
                summary=dict(total=len(cases), by_kind=dict(kinds), optional_checked=optional is not None,
                             untraced_entries=gaps, measured_cases=sum("visits" in c for c in cases),
                             by_classification=dict(Counter(c["classification"] for c in cases))))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("story", type=Path, help="story.json from tools.audit.story")
    parser.add_argument("optional", type=Path, nargs="?", help="optional.json from tools.audit.optional")
    parser.add_argument("--run", type=Path, help="passing Windows log with all three Legacy tests")
    args = parser.parse_args(argv)
    try:
        measured = None
        if args.run:
            lines = args.run.read_text(encoding="utf-8-sig").splitlines()
            measured = balance.measurements(lines)
            require(all(f"Journal: 52 claims, 8 drills, postgame {flag}" in lines for flag in ("false", "true")),
                    "missing the two successful Journal probes")
        data = reconcile(json.loads(args.story.read_bytes()),
                         json.loads(args.optional.read_bytes()) if args.optional else None, measured)
        checks = ROOT / "checks"
        checks.mkdir(exist_ok=True)
        path = Path(tempfile.mkdtemp(prefix="story-review-", dir=checks)) / "story-review.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    except Invalid as exc:
        parser.error(str(exc))
    except (OSError, ValueError, KeyError, IndexError, TypeError, UnboundLocalError, RecursionError):
        parser.error("cannot read the input reports or write to checks")
    print(json.dumps(data["summary"], sort_keys=True))
    print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
