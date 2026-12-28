"""Stage native R2 follow-ups from the private mounted graph and check their receipts."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from tools.inventory.rom import require
from .__main__ import ROOT
from .readiness_layers import Layers

# Positive flags are set, negative flags cleared on a disposable snapshot.
# These describe a test fixture, not a story save or a way to earn a flag.
REGION = {
    1: [3,4,5,6,7,8,9,10,11,12,157], 2: [14,20,21,192],
    3: [20,21,25,27], 4: [44,45,-149], 5: [43,44,45],
    6: [45,50,54], 7: [45,46,47,48,49,50,54],
    8: [55,61,64,65,66,71,73,74,75,128,162,163,164],
    9: [76,80,82,112,165,202], 10: [76,94,166,167,168,259,260,261,262,263,264,265],
    13: [96,119], 14: [105,175,176,177,206,207,208,209,273,274,275,276],
    15: [109,110,111,178,179,180,210,211,212],
    18: [123,124,125,183], 19: [184], 20: [134,135], 21: [139,143,145,146],
}
FLAGS = {
    7:[128,-129,-132],8:[-128,-132],9:[45],10:[-45],18:[76,-116],19:[132,133],
    20:[119,-120],21:[120,-121],29:[82],39:[126,-127],40:[126,-127],
    42:[12],53:[-10],57:[-12],62:[39,-43],63:[39,-43],71:[14,-21],72:[21],73:[14],
    134:[20,-36],135:[20,36,-39],145:[25,-27],146:[25,-27],156:[20,-21],
    187:[44,-45],192:[149],193:[149],194:[149],214:[50],215:[50],
    225:[128,-129],258:[50,51,-54],304:[55,-73,-75],305:[55,74,75],
    306:[55,73,-74],307:[55,73,-74],308:[55,73,-74],309:[-75],310:[75],
    311:[-75],388:[],403:[73],426:[-82],429:[-82],430:[82],487:[-167,-168],560:[93,94],575:[93,94],576:[93,94],577:[93,94],
    581:[113],644:[116,-149],
    649:[-96],890:[-148],
}

# Positions in front of the original door controller or a specific lane.
# In particular, the ship's door first moves a prop and changes the walk grid.
START = {
    57:(192,224),73:(376,320),107:(296,24),116:(128,168),125:(200,32),225:(112,152),226:(112,68),
    237:(203,16),243:(21,88),247:(21,16),268:(80,336),
    315:(192,120),319:(192,120),330:(192,120),336:(192,120),344:(112,96),
    352:(200,107),363:(112,96),366:(192,120),372:(104,84),379:(112,96),
    383:(104,91),388:(56,84),391:(112,96),426:(268,96),430:(268,96),
    480:(88,128),487:(112,215),612:(109,120),876:(168,88),877:(168,88),890:(104,46),
}

# Script-controlled waypoints. Test control and escape at the final stop,
# after observing the exact load for each intermediate destination.
END = {
    39:[19,7,1,152,408],62:[2,8,0,248,248],145:[3,11,0,24,96],
    263:[7,6,1,360,600],306:[8,71,1,288,280],307:[8,71,1,288,280],
    349:[8,40,0,312,368],401:[8,68,0,152,248],
    **{i:[4,1,1,152,584] for i in (192,193,194)},
    876:[6,5,0,120,120],
}


def area(key):
    return list(map(int,key.split("-")))


def prepare(content, report, manifest):
    layers = Layers(content)
    def read(name):
        return json.loads(layers.winner(name).read_bytes())
    rooms = {r["key"]:r for r in read("world/areas.json")["areas"]}
    if isinstance(manifest, Path):
        manifest = [s.split() for s in manifest.read_text().splitlines()]
    headers = {int(row[0]):row for row in manifest}
    selected = {r["edge"] for r in report["follow_up"]}
    result = []
    for r in report["routes"]:
        e = r["edge"]
        i = r["id"]
        physical = i in headers
        if physical and i not in selected:
            continue
        room = e["from"]
        w,a = area(room)
        v = int(headers[i][3]) if physical else 1
        if "map_trigger_index" in e:
            obj = [-1,e["map_trigger_index"]]
        else:
            name = rooms[room]["maps"][v-1]
            segment = next(z for z in read(f"maps/{name}/objects.json")["areas"]
                           if z["key"] == room and z["variant"] == v)
            o = segment["objects"][e["object_index"]]
            obj = [o["list"]["list"],o["list"]["index"]]
        flags = FLAGS.get(i,REGION.get(w,[]) if physical else [])
        c = e.get("condition",{})
        if "flag_set" in c or "flag_clear" in c:
            f = c["flag_set"] if "flag_set" in c else -c["flag_clear"]
            flags = [n for n in flags if abs(n)!=abs(f)]+[f]
        phase = "return" if i in (192,193,194,225,890,949) else "early"
        case = dict(id=i, source=[w,a,v],object=obj,
                    target=area(e["to"])+[e["variant"],*e["dest"]],flags=flags,phase=phase)
        if physical:
            row=headers[i]
            case.update(start=list(map(int,row[4:6])),key=row[6],facing=row[10],
                        relative=bool(e.get("relative")))
        elif e["kind"]=="npc_warp":
            x,y=e["pos"]
            case.update(start=[x,y+20],face="up",turn=3,key="A")
        else:
            rect=e["rect"]
            mode=e["activation"]
            key = {"button":"A","touch_altitude":"A","unknown":"up"}.get(mode["mode"],"none")
            if mode.get("fn")=="0x0802266F":
                key="A"
            case.update(start=[rect["x"]+rect["w"]//2, rect["y"]+rect["h"]//2],key=key)
        if i in START:
            case["start"]=list(START[i])
        if i in (225,226,890):
            case.update(face="up",turn=2)
        if i in (20,42,62,63,192,193,194,258,263,264,268,876,877,890,949):
            case["ticks"]=36000
        if i==225:
            case["leader"]=2
            case["ticks"]=36000
        if i==890:
            case.update(leader=0,level=140,boundary=True)
        if i==388:
            case.update(face="right",turn=36)
        if i==430:
            case.update(phase="return",leader=0,level=85,bandana=True,guard=7)
        if i==120:
            require(case["target"]==[2,42,0,24,86], "door geometry changed")
            case["target"][4]=88
        if i in (73,116):
            case["dormant"]=True
        if i in (22,23):
            case["entry"]="inline_0x08072D04" if i==22 else "inline_0x08072EE4"
        if i==57:
            case.update(key="A",ticks=36000)
        if i in (876,877):
            case["swing"]=128
        if i in END:
            case["end"]=END[i]
        result.append(case)
    return result


def check_view(actor, camera, load):
    require(len(actor) == 8 and actor[:2] == load[:2] and
            (not load[2] or actor[2] == load[2]), "branch final area mismatch")
    x, y = actor[3:5]
    left, top, right, bottom = camera
    if actor[:2] != [0, 50]:
        require(left < x+16 and x < right and top < y+8 and y < bottom,
                "branch outside camera")


def verify(rows, expected):
    """Require the exact phase, source object, flags and target for every trial."""
    wanted = {c["id"]: c for c in expected}
    require(len(wanted) == len(expected), "duplicate native branch case")
    outcomes = {}
    for row in rows:
        case = row["case"]
        i = case["id"]
        require(wanted.pop(i, None) == case, "duplicate or changed branch fixture")
        status = row["status"]
        require(status in {"loading","blocked start","untriggered","trigger only","script active",
                           "competing exit","intermediate","blocked arrival","camera","facing",
                           "escape","cleared"}, "unknown branch result")
        load = row.get("load")
        if status in {"cleared", "script active", "escape", "intermediate", "blocked arrival",
                      "camera", "facing"}:
            require(load and row.get("activation"), "no matching source activation or load")
        if "leader" in case:
            require(row["actor"][0] == case["leader"], "wrong active leader")
        if "level" in case:
            require(row["actor"][1] == case["level"], "wrong active level")
        if case.get("bandana"):
            require(row["actor"][2], "missing equipped accessory")
        if load:
            target = case["target"]
            require(len(load) == 5 and load[:2] == target[:2] and
                    (not target[2] or load[2] == target[2]), "branch load mismatch")
            if not case.get("relative"):
                require(all(type(t) is not int or t == v for t,v in zip(target[3:],load[3:])),
                        "wrong fixed landing")
        if status == "cleared":
            end = case.get("end", load)
            if "end" in case:
                require(row["last"] == end, "wrong scripted continuation")
            check_view(row["arrival"], row["camera"], end)
            if row.get("delayed"):
                check_view(row["before_scene"], row["before_camera"], end)
            if "facing" in case:
                initial = row["before_scene"] if row.get("delayed") else row["arrival"]
                require(initial[5] == ("down","up","left","right").index(case["facing"]),
                        "wrong branch facing")
        outcomes[i] = row
    require(not wanted, "missing branch observations")
    return outcomes


def threshold(rows, case):
    """The late story entrance has a level check without a physical sign."""
    require(len(rows) == 3, "missing or duplicate story boundary probes")
    for row, (who, level, passed) in zip(rows, [(0,139,False),(1,140,False),(0,141,True)]):
        verify([row], [dict(case, leader=who, level=level)])
        require(row.get("activation") and
                (row["status"] == "cleared" if passed else
                 row["status"] == "trigger only" and not row.get("last") and not row.get("trace")),
                "wrong outcome for story boundary")


def exceptions(content, routes, results):
    """Six source records that cannot be used as independent travel."""
    from .r2_native import decode, fits
    layers = Layers(content)
    def read(name):
        return json.loads(layers.winner(name).read_bytes())
    rooms = {r["key"]:r for r in read("world/areas.json")["areas"]}

    def terrain(room):
        names = rooms[room]["maps"]
        require(len(names) == 1, "revisit terrain proof for new variant")
        return decode(read(f"maps/{names[0]}/collision.json")["walk"])

    edges = {r["id"]:r["edge"] for r in routes}
    require({i for i,e in edges.items() if "7-4" in (e["from"],e["to"])} ==
            {262,265,266}, "new route into tournament connector")
    excluded = {}
    for i in (262,265,266):
        e = edges[i]
        rect = e["rect"]
        source = i == 262
        require(e["relative"] and e["kind"] == "map_edge_exit" and
                (e["to"] if source else e["from"]) == "7-4",
                "tournament geometry changed")
        tiles = terrain(e["from"] if source else e["to"])
        x,y = (rect["x"],rect["y"]) if source else e["dest"]
        # Every offset in the trigger, including unaligned positions.
        require(not any(fits(tiles, x+u, y+v) for u in range(rect["w"])
                        for v in range(rect["h"])), "possible tournament passage")
        status = "untriggered" if source else "blocked arrival"
        require(results[i]["status"] == status and results[i]["enabled"],
                "unexpected tournament passage")
        excluded[i] = "isolated layout"
    require(all(results[i]["status"] == "cleared" for i in (263,264)) and
            edges[264]["kind"] == "npc_warp" and edges[264]["to"] == "7-6",
            "missing playable tournament crossing")

    for i in (73,116):
        row = results[i]
        require(edges[i]["condition"].get("never") and row["status"] == "untriggered"
                and row.get("absent_after_refresh") and row["enabled"] is False
                and not row.get("activation"), "dormant trigger became reachable")
        excluded[i] = "disabled at load and refresh"

    # Area entries precede the map header. Both possible flag states
    # cover the smaller rectangle and lead to their own verified exits.
    inner = edges[426]["rect"]
    for i, condition in [(429,"flag_clear"),(430,"flag_set")]:
        outer = edges[i]["rect"]
        require(edges[i]["from"] == edges[426]["from"] == "9-11" and
                edges[i]["condition"] == {condition:82} and
                results[i]["status"] == "cleared" and
                all(outer[k] <= inner[k] and inner[k]+inner[size] <= outer[k]+outer[size]
                    for k,size in [("x","w"),("y","h")]), "uncovered den exit")
    require(results[426]["status"] == "competing exit" and
            results[426]["seen"][-1] == "List(0, 5)" and
            "List(1, 8)" in results[430]["seen"], "missing guard or exit priority")
    excluded[426] = "covered by flag-selected exits"

    # Verify the smallest vertical correction for the full arrival walk.
    floor = terrain("2-42")
    require(edges[120]["from"] == "2-41" and
            all(all(fits(floor,x,y) for x in range(24,41)) == (y == 88)
                for y in (86,87,88)), "review door correction")
    return excluded


def join(content, report, manifest, lines, *, strict=False):
    def records(prefix):
        return [json.loads(line[len(prefix):]) for line in lines if line.startswith(prefix)]
    rows = records("R2 retry ")
    if not rows:
        require(not strict, "missing R2 native follow-ups")
        return
    results = verify(rows, prepare(content,report,manifest))
    threshold(records("R2 threshold "), results[890]["case"])
    guard = records("R2 guard ")
    check = verify(guard, [dict(results[430]["case"],bandana=False)])[430]
    require(check["status"] == "untriggered" and check["actor"][2] is False and
            "List(1, 8)" in check["seen"] and not check.get("last"), "guard denial missing")
    excluded = exceptions(content, report["routes"], results)
    physical = {r["edge"] for r in report["follow_up"]}
    counts = Counter()
    pending = []
    for i, r in results.items():
        kind = "physical" if i in physical else "script"
        status = r["status"]
        route = report["routes"][i]
        route["branch"] = r
        counts[kind + "_cases"] += 1
        if r.get("load"):
            counts[kind + "_loads"] += 1
        if status == "cleared":
            counts[kind + "_cleared"] += 1
            if "end" in r["case"]:
                counts["script_waypoints"] += 1
        elif i in excluded:
            route["exception"] = excluded[i]
            counts[kind + "_excluded"] += 1
        else:
            edge = route["edge"]
            pending.append(dict(edge=i,category=kind,source=edge["from"],destination=edge["to"],
                                result=status,activated=bool(r.get("activation")),loaded=bool(r.get("load"))))
    counts["pending"] = len(pending)
    counts["primary_cleared"] = len(report["routes"]) - len(results)
    report["summary"]["branches"] = dict(counts)
    report["branch_review"] = pending
    report["nonplayable"] = excluded
    require(not strict or not pending, f"unresolved native transitions {pending}")


def write_review(report, path):
    if "branch_review" in report:
        with (path/"branch-review.csv").open("w",encoding="utf8",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=["edge","category","source","destination","result","activated","loaded"])
            writer.writeheader()
            writer.writerows(report["branch_review"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path,help="private r2_native run folder")
    parser.add_argument("--content",type=Path,default=ROOT/"userdata/content")
    args=parser.parse_args()
    path=args.directory.resolve()
    require(path.is_relative_to((ROOT/"checks").resolve()), "use the private checks directory")
    report=json.loads((path/"routes.json").read_bytes())
    cases=prepare(args.content,report,path/"approaches.txt")
    (path/"branches.json").write_text(json.dumps(cases,indent=2)+"\n",encoding="utf8")
    print(len(cases),"native branch cases")

if __name__ == "__main__":
    main()
