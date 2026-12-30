"""Synthetic negative checks for the private R1–R8 join."""
from copy import deepcopy
import unittest

from tools.audit import consolidated as audit
from tools.audit import readiness_rewards
from tools.inventory.rom import Invalid


class ConsolidatedTests(unittest.TestCase):
    def test_pickup_receipts_require_both_walks_shared_alias_and_cold_progress(self):
        aliases = [(225, 273), (227, 179), (234, 308), (235, 271)]
        rows = [dict(flag=i, area=i, slot=1, role="capsule") for i in range(217, 243)]
        rows.extend(dict(flag=i, area=a, slot=0, role="alias") for i, a in aliases)
        stats = {4, *range(244, 272)} - {263, 265}
        rows.extend(dict(flag=i, area=i, slot=2, role="stat") for i in stats)
        journal = [dict(receipt=i, source=dict(role="capsule", area=i)) for i in range(217, 243)]
        journal += [dict(receipt=i, source=dict(role="npc" if i < 27 else "ring")) for i in range(10, 36)]
        data = dict(inventory=dict(pickups=rows), journal=journal)

        def slot(ids, frame):
            return dict(progress=dict(quests=dict.fromkeys(range(166), "complete"),
                                      rewards=[f"optional.{i}" for i in sorted(ids)], events=["ii.field.322"]),
                        story=dict(chars=[], play_frames=frame))

        physical = {*range(217, 243), *range(10, 27)}
        paid = physical | set(range(27, 36))
        after = paid | {4, *range(244, 272), 1190}
        args = [data, slot(physical, 1), slot(physical, 2), slot(paid, 3),
                slot(paid, 4), slot(after, 5), slot(after, 6)]
        validate = readiness_rewards.second
        self.assertEqual(validate(*args)[273, 0], "shared receipt")
        for i in range(1, 7):
            bad = deepcopy(args)
            bad[i]["progress"]["rewards"][-1] = "optional.999"
            with self.subTest(slot=i), self.assertRaises(Invalid):
                validate(*bad)
        bad = deepcopy(args)
        bad[-1]["story"]["chars"].append({})
        with self.assertRaises(Invalid):
            validate(*bad)
        bad = deepcopy(args)
        a, b = bad[0]["inventory"]["pickups"][:2]
        a["flag"], b["flag"] = b["flag"], a["flag"]
        with self.assertRaises(Invalid):
            validate(*bad)
        rows[26]["area"] = 179
        with self.assertRaises(Invalid):
            validate(*args)

    def test_namespaced_rows(self):
        rows = [dict(game=game, category=kind, id="0") for game, kind in
                (("buu", "item"), ("buu", "equipment"), ("legacy2", "item"))]
        self.assertEqual(len(audit.index(rows, "game", "category", "id")), 3)
        with self.assertRaises(Invalid):
            audit.index(rows + rows[:1], "game", "category", "id")

    def test_story_checks_ids_even_if_total_matches(self):
        labels = [str(i) for i in range(91)]
        before = dict(story=dict(rows=[dict(kind="Quest", id=i) for i in labels]))
        prompts = {i: dict(scope="reference", question=i) for i in labels}
        reference = dict(review=dict(Quest=prompts))
        audit.story_questions(before, reference)
        prompts["new"] = prompts.pop("90")
        with self.assertRaises(Invalid):
            audit.story_questions(before, reference)

    def test_one_shared_legacy_sign_requires_both_visits(self):
        rows, entries = [], []
        for i in range(22):
            label = {0: "Label2", 21: "Label1"}.get(i, f"II{i:02}")
            room = 250 if i in (0, 14) else i
            visits = dict(shared_with="II14") if i == 0 else dict(Full=[{}], Main=[{}])
            rows.append(dict(register=label, game="legacy2", category="gate", first_visits=visits,
                             id=f"{room:03}.00{int(i == 0)}"))
            entries.append(dict(Key=label, Era="II", Location=str(room), Result="verified",
                                **{"Evidence link": "R2.md"}))
        for i in range(1, 27):
            label = f"III{i:02}"
            rows.append(dict(register=label, game="buu", category="gate", id=f"1-{i}.0.1"))
            entries.append(dict(Key=label, Era="III", Location=f"1-{i}.1", Result="verified",
                                **{"Evidence link": "R2.md"}))
        self.assertEqual(len(audit.gates(rows, entries)), 48)
        for i, visits in ((0, dict(shared_with="II13")), (14, dict(Full=[{}])), (19, {})):
            bad = deepcopy(rows)
            bad[i]["first_visits"] = visits
            with self.assertRaises(Invalid):
                audit.gates(bad, entries)

    def test_missing_variant_replaced_by_duplicate(self):
        rows = [("buu", "save_point", f"{i}-1.0.1") for i in range(43)]
        lines = [f"R8 pad {i} 1 1 1" for i in range(43)]
        lines += [f"R8 pad 99 {i} 1 1" for i in range(1, 103)]
        lines += ["R8 pad 7 1 2 1", "R8 pad 6 20 1 0", "R8 pad 18 9 1 0", "test result: ok. 1 passed"]
        log = "\n".join(lines)
        self.assertEqual(audit.pads(log, rows), 148)
        for bad in ("7 1 2 1", "18 9 1 0", "99 102 1 1"):
            with self.assertRaises(Invalid):
                audit.pads(log.replace("R8 pad " + bad, "R8 pad 7 1 1 1"), rows)

    def test_field_placements_cannot_be_counted_from_geometry(self):
        record = dict(role="field", room=4, slot=0, cls=23, at=[14, 9], when={"always": True})
        combat = dict(legacy1=dict(placements=[record]), legacy2=dict(placements=[]))
        site = dict(game=1, source=4, slot=0, source_class=23, source_at=[14, 9],
                    condition={"always": True})
        with self.assertRaises(Invalid):
            audit.patrols([site], combat)
        site["probe"] = {"input": 2}
        self.assertEqual(audit.patrols([site], combat)[1, 4, 0], "patrol probe")
        site["replay"] = {"frame": 123}
        self.assertEqual(audit.patrols([site], combat)[1, 4, 0], "patrol replay")
        for bad in (dict(site, slot=1), dict(site, source_class=24), dict(site, source_at=[9, 14])):
            with self.assertRaises(Invalid):
                audit.patrols([bad], combat)

    def test_museum_requires_both_partners_and_later_donations(self):
        names = ["museum", "cafe", "z", "flight", "vegeta"]
        data = dict(observer="A", runs={name: dict(observer="A") for name in names},
                    pickups={str(i): dict(frame=i) for i in range(43, 83)},
                    donations={str(i): i + 50 for i in range(43, 83)},
                    flights={k: [dict(raw=i, pixels=1) for i in (15, 17)] for k in ("flight", "vegeta")})
        audit.museum(data, "A")
        with self.assertRaises(Invalid):
            audit.museum(data, "B")
        data["donations"]["80"] = 80
        with self.assertRaises(Invalid):
            audit.museum(data, "A")
        data["donations"]["80"] = 150
        data["flights"]["vegeta"][1]["pixels"] = 0
        with self.assertRaises(Invalid):
            audit.museum(data, "A")
