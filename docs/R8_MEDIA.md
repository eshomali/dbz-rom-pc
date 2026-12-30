# R8 Windows storage failures during play

The [gameplay test](../tests/r8_media.py) starts a fresh Legacy I campaign with the locally installed content. A 2,520-frame controller route visits the first house, saves twice and returns to the island. It earns four different files for slot one, covering the manual save, the checkpoint and both backups. Every failure runs against a disposable copy.

## Results

| Action after launcher Continue | Input frames | Previous saved frames | New saved frames | Title Continue after retry |
| --- | ---: | ---: | ---: | --- |
| Save at the house | 618 | 1,675 | 1,889 | House, `i.area.01` |
| Finish the house search and cross to the island | 981 | 2,413 | 2,564 | Island, `i.area.00` after explicit checkpoint recovery |

The Windows release produced the expected results in two clean runs. The test compared the complete bytes of all four files after each retry with the corresponding clean run. It checked for abandoned temporary files and verified the original profile remained unchanged.

**Partial writes.** The [Windows test build](../engine/crates/wf-native/src/storage/media.rs) wrote half of each new temporary file, synced it, checked its size and returned the Windows disk-full error (112). It first interrupted the primary write and then interrupted the backup write on retry. Each failure left both old files untouched and the new save pending. The third attempt succeeded on the same simulation frame. Both the manual and crossing results matched the release. Each loaded into the expected playable area through the release title screen.

**Read-only files.** The Windows release encountered real access-denied errors (5) when each of the four destination files had its read-only attribute set. A failed backup replacement left both files untouched. A failed final rename left the primary intact and a copy of that same generation in the backup, because the backup had already rotated. Each retry restored write access on the disposable copy and repeated the same controller inputs in a fresh process.

## Repeat on Windows

From the repository root with the imported packs available, run

```powershell
pwsh -NoProfile -File .\Build-Windows.ps1 -Test
python -B tests/r8_media.py
```

Use `--exe` for a specific release or `--observer` for the corresponding native test executable. The script records both executable hashes and keeps the profiles, observer log and title captures under `checks\r8close\media`.

Only the ignored Windows test can arm the partial-write hook. These runs exercise real temporary files and inject the disk-full code at the write boundary. They do not exhaust a physical disk, simulate hardware loss or exercise desktop dialog buttons. See the [recovery guide](R8_STORAGE.md) for the per-file guarantees and restore choices.
