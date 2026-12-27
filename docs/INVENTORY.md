# Local campaign inventory

Run this diagnostic from the repository root with Python 3.10 or newer. It opens local files read-only, writes a JSON report to standard output and runs without network access or third-party packages. It does not install, launch or convert either Legacy game.

## Usage

Pass one or more standalone US images in any order. The example uses short local filenames. Replace each with the actual path. There is no need to rename or copy a file.

```powershell
python -B -m tools.inventory ".\input\legacy1.gba" ".\input\legacy2.gba"
python -B -m tools.inventory ".\input\buu.gba" --base ".\userdata\content\base"
```

For one report covering all three titles, redirect the output into the ignored checks directory. Use PowerShell 7.

```powershell
New-Item -ItemType Directory -Force -Path .\checks | Out-Null
python -B -m tools.inventory ".\input\legacy1.gba" ".\input\legacy2.gba" ".\input\buu.gba" --base ".\userdata\content\base" > .\checks\inventory.json
```

Check `$LASTEXITCODE` before using redirected output. A successful run returns 0. An input error returns 2 with a diagnostic on standard error. The CLI writes no partial JSON on failure. Shell redirection can truncate a previous report, so give any report you want to preserve a separate name.

| Title | Tested US cartridge | What is inspected |
| --- | --- | --- |
| The Legacy of Goku | ALGE, revision 0 | Area links, collision-mask references, actor and item placements, trigger types, quest tasks and actions, player appearances and enemy references. |
| The Legacy of Goku II | ALFE, revision 0 | Maps, area links, spawn lists, class references, forms, journal predicates, event steps and script calls. |
| Buu’s Fury | BG3E, revision 0 | Input identity. Adding `--base` checks the matching imported pack’s indices, references, player animation coverage and the Grand Kai checkpoint. |

All tested inputs are standalone 8 MiB files. The [reader](../tools/inventory/rom.py) checks the GBA header and exact published SHA-1 identifiers before interpreting any table. It also recognizes the alternate fingerprint listed in [wf-rom](../engine/crates/wf-rom/src/lib.rs), subject to the same size and header checks. That alternate file has not been exercised here. BLFE and BUFE compilations, edited images, missing files and duplicate titles are rejected. File names and extensions never select a reader.

## Interpreting results

- `schema` versions the report. Each entry under `titles` has a reader revision. A title can be scanned independently. The earlier games do not depend on the Buu install.
- Counts represent table entries or placements. Multiple placements can refer to one actor, and a room can have multiple layouts. An event list is neither a quest nor proof that an event runs during play.
- Legacy I reports the IDs of quests whose only direct action awards XP and which are never explicit prerequisites. These need a separate test for hidden dependencies. The field is a screening aid.
- Legacy II counts static call instructions inside accepted event lists. Loops, conditional branches and repetition during play affect actual invocation counts. Compressed text is checked structurally without decoding it. Journal conditions are counted separately. Unclassified records and uncertain operations remain visible.
- For a player sprite to pass the ten-action check, every required action needs nonempty up, down, left and right frame sequences with in-range indices. Transform is tracked separately. This checks references only. Timing, age, costume, collision and actual visual fit require review.
- The report contains counts, IDs, public input identifiers and diagnostic offsets. It omits source paths, dialogue, artwork, sound, script bodies, credentials and save data. Keep local reports out of Git.

## Reproducing the checks

```powershell
python -B -m unittest discover -s tests -p test_inventory.py -v
```

[Tests](../tests/test_inventory.py) use synthetic data. No game files are necessary. For a local cross-check, run every image separately, then in both combined orders. Match the combined entries to the individual runs, compare source hashes before and after, and run the [Classic regression](../tests/regression.py) with imported Buu content available.

## Format references

The implementation reads record structures directly. It does not import or execute the reference projects.

- Legacy I’s [US layout and revision](https://github.com/smh4004/log1-decomp/blob/12be8041e6a193029183dc0a8a32e587bf15d4e1/README.md), [area and trigger fields](https://github.com/smh4004/log1-decomp/blob/12be8041e6a193029183dc0a8a32e587bf15d4e1/tools/assets/areas.py), [quest object types](https://github.com/smh4004/log1-decomp/blob/12be8041e6a193029183dc0a8a32e587bf15d4e1/tools/assets/quests.py) and [map index and sprite tables](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/re/log1/romdata.py) informed the first reader.
- Legacy II’s [US revision and aggregate counts](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/README.md), [map and area relationships](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/tools/assets/mapassets.py), [party records](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/re/log2/extract_characters.py) and [spawn fields](https://github.com/prof64/buus-fury-decomp/blob/4c19874deb304241d9795fe1d94dda0c4229696b/re/log2/extract_maps.py) inform the area and roster counts.
- The journal structure is inferred from the [menu loop and pointer at 0x08004C80](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/asm/code_08004214.s#L1707-L1779) and validated against the local ALFE file. The [event list format](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/tools/scripts/events.py), [instruction encoding](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/tools/scripts/l2script.py) and [native names](https://github.com/smh4004/log2-decomp/blob/30fe9d15c3bc0fd64203eb5ce9e337103de20ffd/config/script_natives.txt) are pinned to the same source revision.
