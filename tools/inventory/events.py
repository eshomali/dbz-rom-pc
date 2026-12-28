"""Structural Legacy II event audit. No VM execution, decompression or text export."""

from collections import Counter, defaultdict
import struct

from .rom import BUS, Image, Invalid, require

# Read-only data segment in ALFE USA. Event list starts have no single global index.
LO, HI = 0x28724, 0x7FD6BC
KINDS = ("code", "text", "compressed", "format", "compressed_format", "redirect")
# IDs with tentative meanings in the pinned native-call reference.
UNNAMED = {82, 123, 137}
TENTATIVE = {10, 23, 29, 30, 45, 54, 60, 68, 78, 80, 81, 85, 86, 88, 89, 90, 93,
             94, 95, 96, 97, 99, 100, 117, 118, 126, 128}


def code_calls(rom: Image, start: int):
    """Check bytecode boundaries, including branches past an early end. Count static call sites."""
    calls = Counter()
    jumps = set()
    starts = set()
    pos = start
    furthest = start
    while pos - start < 65536:
        starts.add(pos)
        op = rom.byte(pos)
        pos += 1
        require(op <= 0x1D, "unrecognized operation")
        if op == 0x11 and pos > furthest:
            require(jumps <= starts, "branch inside an operand")
            return calls
        if op == 0x01 or op == 0x1D:
            size = 1
            if op == 0x1D:
                size = rom.byte(pos)
                pos += 1
            for _ in range(size):
                # Skip a signed value, retaining no literal operands.
                for _ in range(5):
                    octet = rom.byte(pos)
                    pos += 1
                    if octet < 128:
                        break
                else:
                    raise Invalid("oversized literal")
        elif op in (0, 2, 3, 0x12, 0x13, 0x1C) or 0x15 <= op <= 0x1A:
            arg = rom.byte(pos)
            pos += 1
            if op == 2:
                require(arg < 145, "unrecognized native")
                calls[arg] += 1
            elif op in (0x12, 0x13, 0x1C):
                target = pos + (-arg if op == 0x1C else arg)
                jumps.add(target)
                furthest = max(furthest, target)
            elif op != 0:
                require(arg < 17, "invalid variable")
    raise Invalid("script too long")


def step(rom, pos):
    kind = rom.byte(pos + 2)
    require(kind < len(KINDS), "bad step")
    calls = Counter()
    if kind == 0:
        calls = code_calls(rom, pos + 3)
    elif kind == 1:
        require(rom.data.find(b"\0", pos + 4, pos + 2052) >= 0, "unbounded text")
    elif kind in (3, 4, 5):
        arg = rom.pointer(pos + 4)
        require(LO <= arg < HI, "invalid event reference")
        if kind == 3:
            rom.text_ref(pos + 4)
            calls = code_calls(rom, pos + 8)
        elif kind == 4:
            calls = code_calls(rom, arg)
    if kind in (2, 4):
        payload = pos + (4 if kind == 2 else 8)
        require(pos % 4 == 0 and rom.half(payload + 2) == 0x2000, "unexpected compressed header")
    return KINDS[kind], calls


def candidates(data):
    """Yield maximal, zero-terminated runs of pointers to sequentially numbered steps."""
    run = []
    good = True
    region = memoryview(data)[LO:HI]
    for i, (word,) in enumerate(struct.iter_unpack("<I", region)):
        dest = word - BUS
        if LO <= dest < HI:
            if good and dest + 3 <= HI and struct.unpack_from("<H", data, dest)[0] == len(run) + 1:
                run.append(dest)
            else:
                good = False
        else:
            if good and run and word == 0:
                yield LO + 4 * (i - len(run)), run
            run = []
            good = True


def lists(rom: Image):
    """Share the same candidate classification with the per-record audit."""
    for pos in rom.records(0x3B5D28, 145, 4):
        require(rom.pointer(pos) < LO, "native target outside code segment")
    # A structural scan alone mistakes some map tables for single-step scripts.
    # Count only runs with a separate aligned pointer to the start of the list.
    runs = dict(candidates(rom.data))
    links = Counter(raw - BUS for (raw,) in struct.iter_unpack("<I", rom.data)
                    if raw - BUS in runs)
    for addr, entries in runs.items():
        try:
            parsed = [step(rom, addr) for addr in entries]
        except Invalid:
            # Pointer runs in non-event data can pass the numbering test.
            yield addr, "rejected", links[addr], []
            continue
        if not links[addr]:
            yield addr, "unreferenced", 0, parsed
            continue
        # Pinned ALFE symbol index has no start label here. Keep the evidence
        # separate even though the sequence is referenced and all steps parse.
        yield addr, "unlabelled" if addr == 0x3B8140 else "accepted", links[addr], parsed


def scan(rom: Image):
    kinds, calls = Counter(), Counter()
    accepted = rejected = unreferenced = 0
    review, unresolved = [], defaultdict(list)
    for addr, classification, references, parsed in lists(rom):
        if classification == "rejected":
            rejected += 1
            continue
        if classification == "unreferenced":
            unreferenced += 1
            continue
        if classification == "unlabelled":
            review.append({"offset": hex(addr), "steps": len(parsed), "references": references,
                           "static_call_sites": sum(sites.total() for _, sites in parsed)})
            continue
        accepted += 1
        for index, (kind, sites) in enumerate(parsed, 1):
            kinds[kind] += 1
            calls.update(sites)
            for native in sites.keys() & UNNAMED:
                unresolved[native].append({"list": hex(addr), "step": index, "sites": sites[native]})
    return {
        "lists": accepted, "steps": kinds.total(), "step_types": kinds,
        "discarded_pointer_runs": rejected, "unreferenced_runs": unreferenced,
        "unlabelled_sequences": review, "unnamed_native_uses": dict(unresolved),
        "native_table_entries": 145, "native_ids_used": len(calls),
        "static_call_sites": calls.total(), "call_sites_by_native": dict(calls),
        "tentative_native_ids": sorted(TENTATIVE.intersection(calls)),
        "tentative_call_sites": sum(calls[n] for n in TENTATIVE),
    }
