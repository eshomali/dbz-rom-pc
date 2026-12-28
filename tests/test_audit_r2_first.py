"""A chain must start at a verified pad and connect every measured approach."""
import base64
import unittest

from tools.audit.r2_first import (
    check_reading, check_terrain, contact_paths, destinations, field_rows, flight_strip, inspections, walks,
)
from tools.audit.r2_readings import pages, validate
from tools.inventory.rom import Invalid


def sample():
    return [
        "R2 padI 0 80 96",
        "R2 padI 1 32 128",
        "R2 walkI 0 0 80 96 8 32 1 96 128 0 2 0",
        "R2 walkI 1 0 96 128 72 120 0 8 32 2 2 0",
    ]


class Paths(unittest.TestCase):
    def test_contacts_must_be_joined_to_recorded_landings(self):
        line = "R2 reachI strike 2 0 32 40 48 41 2"
        anchors = {2: (0, 0)}
        seen = dict(a=dict(destination=2, arrival=[32, 40]))
        samples = {"a02.object000": dict(strike=[48, 41])}
        self.assertEqual(contact_paths([line], anchors, seen, samples, {}), {"strike": 1})
        for lines in ([], [line, line], [line.replace("32 40", "32 32")],
                      [line[:-1] + "1"], [line.replace("48 41", "40 49")]):
            with self.assertRaises(Invalid):
                contact_paths(lines, anchors, seen, samples, {})

    def test_short_flight_checks_entire_strip(self):
        grid = dict(width=3, height=3, flight=base64.b64encode(bytes([0, 9])))
        flight_strip(grid, (0, 16), (0, 0))
        grid["flight"] = base64.b64encode(bytes([0, 4, 1, 4]))
        with self.assertRaises(Invalid):
            flight_strip(grid, (0, 16), (0, 0))


class Terrain(unittest.TestCase):
    def test_contacts_and_protected_footprints(self):
        line = "R2 hpI 3 6 -10 16 16 40 48 8 12 24 28"
        data = field_rows([line])
        source = dict(hp=-10, rect=[16, 16, 40, 48])
        self.assertEqual(check_terrain(data, "a03.zone006", source)["protected"], [24, 28])
        with self.assertRaises(Invalid):
            check_terrain(data, "a03.zone006", source, [dict(hp=-10, rect=[14, 14, 17, 17])])
        for case in [line.replace("8 12", "7 12"), line.replace("24 28", "32 28"),
                     line.replace("-10", "2"), line.replace("24 28", "8 12")]:
            with self.assertRaises(Invalid):
                field_rows([case])
        with self.assertRaises(Invalid):
            check_terrain(data, "a03.zone006", dict(source, hp=-100))
        with self.assertRaises(Invalid):
            field_rows([line, line])

    def test_break_range_and_unavailable_terrain(self):
        line = "R2 smashI 4 3 1 120 136 98 140"
        data = field_rows([line, "R2 hpI 3 0 -10 161 1481 247 1415 -1 -1 -1 -1"])
        self.assertIsNone(data["a03.zone000"]["active"])
        self.assertEqual(check_terrain(data, "a04.object003", dict(at=[120, 136], kind=1))["strike"],
                         [98, 140])
        with self.assertRaises(Invalid):
            check_terrain(data, "a04.object003", dict(at=[120, 128], kind=1))
        for case in [line.replace("98", "97"), line.replace("98", "-1"), line + " 8"]:
            with self.assertRaises(Invalid):
                field_rows([case])


class FieldCalls(unittest.TestCase):
    def test_boundary_and_direct_quest_link(self):
        key = "a02.zone004"
        zone = dict(rect=[8, 16, 24, 48], talk=[5, 2], mode=3)
        sample = inspections(["R2 noteI 2 4 8 16 3 3 0"])[key]
        source = dict(quests=[], conversations=[dict(id="set05", calls=[dict(entry=2, sources=[key])],
                                                    branches=[dict(boundary=5, next=6)])])
        self.assertEqual(check_reading(key, zone, sample, source)["continuation"], 6)
        for row in [dict(sample, feet=[9, 16]), dict(sample, imported=True), dict(sample, rows=2)]:
            with self.assertRaises(Invalid):
                check_reading(key, zone, row, source)
        source["quests"].append(dict(tasks=[dict(kind="after_talk", conversation=5, entry=2)]))
        with self.assertRaises(Invalid):
            check_reading(key, zone, sample, source)

    def test_unresolved_notice_and_duplicate_observations(self):
        line = "R2 noteI 2 4 8 16 1 1 0"
        key = "a02.zone004"
        self.assertIsNone(check_reading(key, dict(message=True, rect=[8, 16, 24, 48], mode=1),
                                        inspections([line])[key], {}))
        for logs in [[line, line], [line + " 1"], [line[:-1] + "2"], ["R2 noteI 0"]]:
            with self.assertRaises(Invalid):
                inspections(logs)

    def test_notice_payload_and_ground_match(self):
        key = "a31.zone004"
        zone = dict(rect=[600, 0, 722, 220], talk=[0, 2], mode=2)
        payload = dict(source=zone, pages=["One", "Two"], rows=1)
        sample = inspections(["R2 noteI 31 4 680 200 2 1 1"])[key]
        check_reading(key, zone, sample, None, payload)
        for row in [dict(sample, feet=[672, 200]), dict(sample, pages=3)]:
            with self.assertRaises(Invalid):
                check_reading(key, zone, row, None, payload)
        with self.assertRaises(Invalid):
            check_reading(key, dict(zone, talk=[0, 4]), sample, None, payload)
        with self.assertRaises(Invalid):
            validate(b"[]")

    def test_private_text_layout(self):
        rows = pages("abc " * 25)
        self.assertGreater(len(rows), 1)
        for row in rows:
            self.assertLessEqual(len(row.splitlines()), 2)
            self.assertTrue(all(len(line) <= 34 for line in row.splitlines()))
        with self.assertRaises(Invalid):
            pages("contains a\x00control")


class FieldWalks(unittest.TestCase):
    expected = {(0, 0): ("a00.zone000", 1), (1, 0): ("q01.action02", 0)}

    def test_source_order_excludes_edits_and_counts_both_hop_directions(self):
        links = destinations(dict(
            zone=dict(kind="zone", room=1, to=[0, 32, 8]),
            edit=dict(kind="open", room=1),
            duplicate=dict(kind="inverted", room=1),
            extra=dict(kind="exit", room=1, args=dict(to=[2, 16, 32])),
            scene=dict(kind="warp", room=1, args=[3, 48, 16]),
            ledge=dict(kind="hop", room=1)))
        self.assertEqual(list(links.values()), [
            ("zone", 0), ("extra", 2), ("scene", 3), ("ledge.out", 1), ("ledge.back", 1)])

    def test_arrival_is_a_valid_origin(self):
        pads, traces = walks(sample(), self.expected, range(2))
        self.assertEqual(pads[0], (80, 96))
        self.assertEqual(traces["q01.action02"]["start"], traces["a00.zone000"]["arrival"])

    def test_unknown_origin_wrong_target_duplicates_and_incomplete_logs_fail(self):
        log = sample()
        for bad in [log[:-1], log[1:], log + [log[2]], log + [log[0]],
                    [*log[:2], log[3], log[2]],
                    log[:3] + [log[3].replace("96 128", "80 128")],
                    log[:3] + [log[3].replace("120 0", "120 1")],
                    log[:3] + [log[3].replace("72 120", "2040 120")],
                    log[:3] + [log[3].replace("8 32", "8 -1")],
                    log[:3] + ["R2 walkI x"]]:
            with self.subTest(lines=bad), self.assertRaises(Invalid):
                walks(bad, self.expected, range(2))
