"""Synthetic selector regression tests. No mounted pack needed."""
import unittest

if __package__:
    from . import r4_cast_b as cast
else:
    import r4_cast_b as cast


class CastB(unittest.TestCase):
    def test_scope(self):
        rows = [dict(sheet=s, raw=2, group=g, status=t) for s in (227, 228)
                for g in ("Cast", "Party") for t in ("open", "visible")]
        self.assertEqual(cast.targets(dict(rows=rows)), {(228, 2)})

    def test_walk_requires_stand_only_and_no_other_motion(self):
        obj = {"behaviour": [{"op": "stand"}]}
        graph = {0: [{"name": name} for name in cast.SWORD_NODES]}
        entries = [("test", obj)]
        self.assertTrue(cast.sword(entries, graph, 1))
        self.assertFalse(cast.sword(entries, graph, 2))
        graph[1] = {"name": "ChasePlayer"}
        self.assertFalse(cast.sword(entries, graph, 1))
        graph.pop(1)
        obj["behaviour"][0]["op"] = "walk"
        self.assertFalse(cast.sword(entries, graph, 1))

    def test_follow_hits_and_reactions_through_cycles(self):
        tree = {0: dict(state=0, aux=dict(unit="state", raw=1)),
                1: dict(state=1, reaction=[dict(unit="state", raw=0), dict(unit="state", raw=2)]),
                2: dict(state=2, tree=dict(name="Block"))}
        self.assertEqual(cast.closure(0, tree.__getitem__), tree)

    def test_change_to_shield_hit_reaction_reopens(self):
        def node(op, dest=None):
            return dict(name=op, **({} if dest is None else dict(unit="state", raw=dest)))

        aux = node("SubState", 0x1ed)
        graph = {k: dict(tree=node("GotoState", 0x1e6), aux=aux)
                 for k in [0x2e1, 0x1df, 0x1ee, *range(0x1e6, 0x1ec)]}
        graph[0x2e1]["aux"] = node("Idle")
        for k in (0x1df, 0x1e9, 0x1ea):
            graph[k]["aux"] = [node("Sequence"), node("GotoState", 0x1e0), aux]
        graph[0x1ed] = dict(tree=node("Selector"), aux=[
            node("Sequence"), node("IfAttack"), node("IncCounter"), node("GotoState", 0x1e6)])
        for k, action, dest in ((0x1ef, "RaiseShield", 0x1e0), (0x1f0, "ShieldBreak", 0x153)):
            graph[k] = dict(tree=[node("Sequence"), node(action), node("GotoState", dest)],
                            aux=node("Idle"))
        self.assertTrue(cast.shield(graph))
        graph[0x1eb]["aux"] = node("SubState", 0)
        self.assertFalse(cast.shield(graph))

    def test_proof_precedence_and_unknowns(self):
        keys = {(228, 2), (231, 10), (235, 2)}
        draw = dict(path="synthetic", sample=dict(file="shot", pixels=1, label="walk", tick=8))
        rows = cast.classify(keys, {(228, 2): draw}, {(228, 2): "obsolete", (235, 2): "stand"})
        self.assertEqual([r["status"] for r in rows], ["visible", "open", "excluded"])


if __name__ == "__main__":
    unittest.main()
