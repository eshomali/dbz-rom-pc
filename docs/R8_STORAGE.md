# Save inspection and recovery on Windows

Close other copies of the game before restoring. Keep the original profile intact and try recovery on a copy first. The examples use a disposable profile under `checks`. Run them from the repository root with your own installed content.

```powershell
$testProfile = '.\checks\r8\my-profile-copy'
$game = @('--headless', '--content', '.\userdata\content', '--data', $testProfile,
          '--no-mods', '--campaign', 'legacy-one')
.\bin\buus-fury.exe @game --save-report
```

The profile directory contains `saves\legacy-one` for the combined campaign. For Classic, omit the last two arguments in `$game` and inspect `saves`. Each profile has three independent manual slots and its own options.

The report reads every expected file independently, including all backups. It marks missing or invalid files, shows elapsed simulation frames for readable slots and prints a restore command beside each usable recovery source. It never selects a source, repairs files or writes lock files. A damaged backup alone does not prevent loading a healthy manual save.

## Choose one source

| Command to append to `.\bin\buus-fury.exe @game` | Source for slot 1 |
| --- | --- |
| `--restore-slot 1` | `slot1.sav.bak`, the prior manual copy |
| `--recover-slot 1` | `slot1.sav.checkpoint`, the latest completed crossing |
| `--recover-previous 1` | `slot1.sav.checkpoint.bak`, the preceding crossing |
| `--restore-slot options` | `options.sav.bak` |

Use `2` or `3` for another slot. Crossing recovery is available only in campaign profiles. Choose one action per invocation, rerun the report and check Continue. A deliberate restore can take you back to an earlier point.

If an existing primary fails validation, desktop recovery offers only readable sources. The prompt shows the slot number, source and saved play time. Choose Yes to restore, No to try the next copy or Cancel to stop. A missing primary can reflect an intentional deletion, so only an explicit command revives it. If no source validates, preserve the directory and look for another intact copy.

Restoring checks the source again under lock. It preserves the displaced primary as `.before-restore-*`, even if oversized or damaged, and leaves the source intact. A failed archive stops the operation. When a later crossing encounters a damaged checkpoint within the size limit, it preserves the damaged bytes as `.before-repair-*` and keeps the older checkpoint backup. A locked or oversized checkpoint requires attention and does not block a separate manual write.

## Save guarantees and limits

Each changed manual slot must validate, match the expected disk state and retain at least its previous elapsed time. The game checks all planned changes before publishing any of them. Each individual file uses a lock, a synced temporary file, a read-back comparison and a final rename in the same directory. Existing raw bytes are preserved when backing up older formats. Unchanged files stay untouched.

Separate files can belong to different generations after an interrupted write. Retrying in the same session skips files already published so their backups remain intact. A fresh process can inspect every surviving file with `--save-report`. Orphaned temporary files are ignored. This is a per-file guarantee. A physical power failure or loss of the entire disk remains outside these tests.

## Verification

The [storage unit tests](../engine/crates/wf-native/src/storage/tests.rs) cover stale sessions, a clock regression, partial publication and retry, Windows sharing violations, truncated or oversized files, damaged backups and options. The [Windows gameplay checks](R8_MEDIA.md) also exercise access denied on actual read-only files and a simulated disk-full error after half of a temporary file has reached disk. The test checks the primary and backup for both manual saves and crossing checkpoints.

A normal manual save refuses to overwrite a later play clock. A crossing checkpoint follows the current attempt. Loading an earlier manual save and reaching the next crossing faster can produce a checkpoint with a smaller clock than the previous attempt. Its predecessor moves to `.checkpoint.bak`. Only an explicit restore replaces a manual save with that checkpoint.

The [Windows release check](../tests/r8_storage.py) uses isolated copies of two controller-earned profiles. Supply the deferred Journal run directory containing `profile\saves\legacy-one\slot1.sav` and its backup, followed by an early third-era profile containing both crossing generations.

```powershell
python -B tests/r8_storage.py $journalRun $crossingProfile --exe .\bin\buus-fury.exe
```

It checks inspection, a denied replacement and retry through gameplay, three restore choices, damaged sources, title Continue, independent sibling slots and a fresh round trip through the first house. All generated data stays under `checks\r8\storage`.
