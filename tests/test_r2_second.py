import struct
import unittest

from tools.audit import r2_second, r2_variants, readiness_cases, readiness_layers
from tools.inventory.legacy2 import scene_layouts
from tools.inventory.rom import BUS, Image, Invalid


def fixture():
    cases = [dict(register=v["Key"], state=v["Fighter"], category="gate", game="legacy2")
             for v in readiness_cases.register().values() if v["Era"] == "II"]
    trace = [f"R2 door {u}->{v} start=(16, 24) feet=(16, 56) actor={row['state']} hint=X  Go"
             for row in cases if (action := r2_second.ACTIONS.get(row["register"]))
             for u, v in [action]]
    return cases, trace


class SecondEvidence(unittest.TestCase):
    def test_basement_requires_a_continuous_loop_and_both_selector_checks(self):
        rooms = [256, 255, 256, 257, 258, 257, 258, 255]
        prefix = ["Party ii.blueprints Trunks", "R2 dreamII 8->14", "R2 basementII before locked"]
        lines = [f"R2 basementII {a}->{b} {i} 8 {i+1} 8"
                 for i, (a, b) in enumerate(zip(rooms, rooms[1:]))]
        end = ["R2 basementII after 258 259"]
        self.assertEqual(len(r2_variants.basement((prefix + lines + end) * 2, [0, 8])), 2)
        for broken in (prefix + lines, prefix + lines[1:] + end,
                       prefix + lines[:3] + [lines[3].replace("3 8", "6 8")] + lines[4:] + end):
            with self.assertRaises(Invalid):
                r2_variants.basement(broken, [0, 8])

    def test_story_windows_reject_a_missing_visit_or_an_extra_open_door(self):
        links, lines = [], []
        parties = set()
        for b, (a, goal, flag, until) in r2_variants.WINDOWS.items():
            parties.update((goal, until))
            links.append({"from": a, "to": b, "mounted": True,
                          "condition": None if a == 135 else (2 << 16 | flag)})
            lines.append(f"R2 windowII {a}->{b} {goal} start=(100, 104) feet=(104, 112)")
        lines.extend(f"Party {goal} Gohan" for goal in parties)
        self.assertEqual(len(r2_variants.story_windows(lines, links)), 10)
        for bad in (lines[1:], lines + lines[:1],
                    [lines[0].replace("ii.gravity", "ii.trail")] + lines[1:]):
            with self.assertRaises(Invalid):
                r2_variants.story_windows(bad, links)
        with self.assertRaises(Invalid):
            r2_variants.story_windows(lines, links + [{"from": 135, "to": 245, "mounted": True,
                                                       "condition": None}])

    def test_both_stair_directions_use_the_connected_lower_ground(self):
        edge = dict(kind="door", condition=None, gate=None, review=False)
        enter = {**edge, "from": 10, "to": 11, "rect": [240, 96, 249, 121], "at": [120, 500]}
        leave = {**edge, "from": 11, "to": 10, "rect": [72, 488, 161, 505], "at": [240, 116]}
        links, _ = readiness_layers.passages([enter, leave], [10])
        self.assertEqual(links[0]["threshold"], [240, 144, 249, 153])
        self.assertEqual(links[1]["landing"], [240, 144])

    def test_island_flights_need_a_connected_main_shore(self):
        shore = {"from": 305, "to": 306, "kind": "edge", "rect": [0, 0, 16, 8],
                 "at": [96, 120], "condition": None, "review": False, "gate": None}
        back = {**shore, "from": 306, "to": 305}
        _, roots = readiness_layers.passages([shore], [306])
        self.assertNotIn(301, roots)
        _, roots = readiness_layers.passages([shore, back], [306])
        self.assertEqual([roots[i] for i in (299, 300, 301)], [[306]] * 3)
        _, roots = readiness_layers.passages([shore, back], [298, 306])
        self.assertEqual([roots[i] for i in (299, 300, 301)], [[298], [298], [306]])
        self.assertNotIn(312, roots)

    def test_island_landings_need_both_walks_and_the_final_point(self):
        targets = {(300, 301): [184, 184], (301, 300): [512, 344]}
        walks = [dict(room=a + 102, destination=b + 102, arrival=pt)
                 for (a, b), pt in targets.items()]
        r2_variants.island_walks(targets, walks)
        for broken in (walks[:1], walks + walks[:1], [dict(walks[0], arrival=[0, 32]), walks[1]]):
            with self.assertRaises(Invalid):
                r2_variants.island_walks(targets, broken)

    def test_all_guided_rooms_require_a_matching_objective_and_both_routes(self):
        from tools.audit import route
        import re
        src = (route.SOURCE / "second.rs").read_text(encoding="utf8")
        order = [0] + [int(x) for x in re.findall(r'\((\d+),\s*"', route.table(src, "AREAS"))]
        goals = [dict(game="legacy2", category="objective", id=f"ii.test.{n}", source=f"(area {n})",
                      visits=[dict(Route="Full"), dict(Route="Main")]) for n in order]
        lines = [f"step {i} ii.test.{n} room {i + 42} leader 0" for i, n in enumerate(order)]
        detour = ["step 0 ii.test.0 room 47 leader 1"]
        self.assertEqual(r2_variants.story_rooms(lines + detour, goals)[0], order)
        with self.assertRaises(Invalid):
            r2_variants.story_rooms(lines[1:] + detour, goals)
        goals[0]["visits"] = [dict(Route="Full")]
        with self.assertRaises(Invalid):
            r2_variants.story_rooms(lines, goals)

    def test_secondary_scene_requires_a_valid_second_header(self):
        data = bytearray(384)
        data[2] = 2
        struct.pack_into("<I", data, 44, BUS + 64)
        struct.pack_into("<2I", data, 64, BUS + 100, BUS + 196)
        self.assertEqual(scene_layouts(Image(bytes(data)), 0), (96, 192))
        data[2] = 1
        self.assertEqual(scene_layouts(Image(bytes(data)), 0), (96,))
        struct.pack_into("<I", data, 68, BUS + 376)
        for count in (0, 2, 3):
            data[2] = count
            with self.assertRaises(Invalid):
                scene_layouts(Image(bytes(data)), 0)

    def test_variant_log_needs_both_stages_and_late_crossings(self):
        lines = ["R2 layoutsII ii.training.end 9", "R2 layoutsII ii.south 9"]
        pairs = [(109, 110), (109, 110), (109, 118), (118, 109), (205, 204), (205, 206)]
        for u, v in readiness_layers.CITY:
            a, b = (51 if u == 64 else 170), v + 102
            pairs.extend(((a, b), (b, a)))
        walks = [dict(room=a, destination=b, arrival=[0, 0]) for a, b in pairs]
        walks.append(dict(room=206, destination=205, arrival=[488, 824]))
        self.assertEqual(r2_variants.observations(lines * 2, walks), 2)
        for bad in (lines[:-1], lines + lines[:1], [s[:-1] + "0" for s in lines]):
            with self.assertRaises(Invalid):
                r2_variants.observations(bad, walks)
        for bad in (walks[1:], walks[:-2] + walks[-1:], walks + [walks[4]],
                    walks[:-1] + [dict(walks[-1], arrival=[488, 984])]):
            with self.assertRaises(Invalid):
                r2_variants.observations(lines, bad)

    def test_late_east_door_has_independent_arrival(self):
        base = dict(kind="edge", condition=None, gate=None, review=False,
                    rect=[1000, 168, 1009, 257], at=[0, 352])
        east = {**base, "from": 7, "to": 8}
        west = {**base, "from": 8, "to": 7}
        links, _ = readiness_layers.passages([east, west], [8])
        self.assertEqual(links[0]["threshold"][1], 192)
        self.assertEqual(links[0]["additional"], [dict(to=8, threshold=[1000, 136, 1009, 192],
                                                       landing=[0, 404], after="ii.training.end")])

    def test_late_southern_edge_keeps_both_mask_boundaries(self):
        edge = dict(kind="edge", condition=None, gate=None, review=False)
        north = {**edge, "from": 104, "to": 103, "rect": [64, 0, 97, 17], "at": [480, 976]}
        south = {**edge, "from": 103, "to": 104, "rect": [480, 976, 513, 993], "at": [64, 0]}
        links, _ = readiness_layers.passages([north, south], [103])
        self.assertEqual(links[0]["landing"], [496, 984])
        self.assertEqual(links[0]["late"]["landing"], [496, 824])
        self.assertEqual(links[1]["late"]["threshold"], [480, 816, 513, 833])
        self.assertEqual(links[1]["threshold"], south["rect"])

    def test_all_follow_ups_require_a_walk_or_a_specific_exception(self):
        links = [{"id": f"travel.{n:03}", "from": 68, "to": n % 200, "mounted": True}
                 for n in range(655)]
        links[0].update({"from": 1, "to": 19, "mounted": False, "reason": "timeline restricted"})
        links[220].update(mounted=False, duplicate_of="travel.218")
        walks = [dict(room=170, destination={54: 50, 64: 51, 141: 63, 145: 64}.get(n, n + 102))
                 for n in range(200)]
        lines = ["Party ii.pepper Trunks", "Party ii.future.18 Trunks"]
        report = r2_variants.follow_up(lines, walks, links)
        self.assertEqual(len(report["walked"]), 30)
        self.assertEqual((report["guarded"], report["duplicate"]), ("travel.000", "travel.220"))
        for broken in (walks[:22] + walks[23:], walks + [walks[22]]):
            with self.assertRaises(Invalid):
                r2_variants.follow_up(lines, broken, links)
        with self.assertRaises(Invalid):
            r2_variants.follow_up(lines[:-1], walks, links)
        links[220].update(duplicate_of="travel.219")
        with self.assertRaises(Invalid):
            r2_variants.follow_up(lines, walks, links)

    def test_cannot_repurpose_secondary_header_or_exchange_two_maps(self):
        rows = [dict(game="legacy2", category="area", id=str(i), source=f"layout={i:x}") for i in range(327)]
        rows.extend(dict(game="legacy2", category="map", id=f"{i:x}",
                         source=f"areas=[{i}]" if i < 327 else "no area reference") for i in range(336))
        self.assertEqual(len(r2_second.layout_refs(rows)["secondary_candidates"]), 9)
        for index in (0, -1):
            broken = rows.copy()
            broken[index] = dict(broken[index], source="areas=[1]" if index < 0 else "layout=1")
            with self.assertRaises(Invalid):
                r2_second.layout_refs(broken)

    def test_trophy_requires_early_party_and_late_return(self):
        lines = ["Party ii.imperfect Piccolo"]
        later = [dict(actor="Gohan Lv 50")]
        for n in range(390, 394):
            for a, b in ((n, n+1), (n+1, n)):
                lines.append(f"R2 walkII {a} 10 20 20 30 {b} 20 30 1 0 1")
        self.assertTrue(r2_second.shared_trophy(lines, later))
        self.assertFalse(r2_second.shared_trophy(lines[1:], later))
        self.assertFalse(r2_second.shared_trophy(lines[:-1], later))
        self.assertFalse(r2_second.shared_trophy(lines, [dict(actor="Gohan")]))

    def test_zero_condition_requires_specific_door_geometry_and_return(self):
        for (u, v), (x, y, height) in readiness_layers.CITY.items():
            door = dict(kind="door", condition=0, gate=None, review=False,
                        rect=[x, y, x + 9, y + 29], at=[112, height])
            door.update({"from": u, "to": v})
            reverse = {**door, "from": v, "to": u, "condition": None}
            self.assertFalse(readiness_layers.passages([door], [u])[0][0]["mounted"])
            links, roots = readiness_layers.passages([door, reverse], [u])
            self.assertTrue(all(row["mounted"] for row in links))
            self.assertEqual(links[0]["reason"], "city milestone")
            self.assertIn(u, roots[v])
            for bad in [dict(door, at=[113, height]), dict(door, review=True),
                        dict(door, kind="edge"), dict(door, rect=[x, y, x + 8, y + 29])]:
                self.assertEqual(readiness_layers.excluded(bad), "unresolved condition")

    def test_shared_threshold_requires_exact_direct_match(self):
        direct = dict(kind="edge", condition=None, gate=None, review=False,
                      rect=[8, 0, 57, 17], at=[224, 56])
        direct.update({"from": 103, "to": 102})
        reverse = {**direct, "from": 102, "to": 103}
        copy = dict(direct, condition=0)
        links, _ = readiness_layers.passages([direct, reverse, copy], [102])
        self.assertEqual(links[2]["duplicate_of"], links[0]["id"])
        self.assertEqual([r["mounted"] for r in links], [True, True, False])
        copy["at"] = [224, 64]
        self.assertEqual(readiness_layers.passages([direct, reverse, copy], [102])[0][2]["reason"],
                         "unresolved condition")

    def test_walks_are_not_staged_threshold_counts(self):
        lines = [f"R2 padII {r} 40 80" for r in range(46, 102)]
        lines += ["R2 actionII 46 40 80 16 40", "R2 walkII 46 16 40 0 24 102 40 80 1 0 1"]
        lines += [f"R2 walkII {102 + n % 204} 40 80 {n} 24 {102 + (n+1) % 204} 40 80 1 0 1"
                  for n in range(550)]
        tail = ["R2 reachII 260 rooms 551 crossings 1 local actions",
                "Checked field links [131, 677], 9 denied to this leader, 250 connecting rooms",
                "R2 ridge 188->191 447 568 returned at ii.virus", "R2 ridge 188->192 451 752 returned at ii.gero"]
        evidence = r2_second.exploration(lines + tail)
        self.assertEqual((evidence["crossings"], evidence["denied"]), (551, 9))
        for counts in ("143, 677", "143, 681"):
            current = [line.replace("131, 677", counts) for line in tail]
            self.assertEqual(r2_second.exploration(lines + current), evidence)
        for counts in ("131, 681", "142, 681", "143, 680"):
            incomplete = [line.replace("131, 677", counts) for line in tail]
            with self.assertRaises(Invalid):
                r2_second.exploration(lines + incomplete)
        for bad in (lines[:-1] + tail, lines + tail[:1], lines[1:] + [lines[1]] + tail,
                    lines[:-1] + [lines[-1].replace("40 80", "80 40", 1)] + tail,
                    lines[:56] + lines[57:] + tail, lines + [tail[0].replace("260", "261")] + tail[1:],
                    lines + tail[:-1], lines + tail[:-1] + [tail[-1].replace("192", "191")]):
            with self.assertRaises(Invalid):
                r2_second.exploration(bad)

    def test_two_labels_and_two_visits(self):
        cases, trace = fixture()
        self.assertEqual(r2_second.integrate(cases, trace + trace)["approaches"], 20)
        by_key = {v["register"]: v for v in cases}
        self.assertEqual(len(by_key["Label1"]["field_runs"]), 2)
        self.assertNotIn("field_runs", by_key["Label2"])
        self.assertEqual(by_key["II04"]["status"], readiness_cases.OPEN)
        self.assertIn("field_runs", by_key["II05"])

    def test_reject_partial_and_staged_on_trigger(self):
        cases, trace = fixture()
        for lines in [trace[1:], [trace[0].replace("16, 24", "16, 56")] + trace[1:],
                      trace + ["R2 door broken"]]:
            with self.assertRaises(Invalid):
                r2_second.integrate(cases, lines)

    def test_custom_install_needs_fresh_review(self):
        cases, trace = fixture()
        r2_second.integrate(cases, trace, True)
        self.assertEqual({v["status"] for v in cases}, {readiness_cases.OPEN})
