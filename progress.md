# progress.md: Imervue

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: S-10, X-9, X-10, X-18).

## Open

- [BLOCKED] Pillow 13.0.0 still has one advisory: GHSA-rr9w-vmjp-9cg9, a crash when `ImageMath` divides `-2147483648` by `-1`. It cannot be reached from here: nothing in `Imervue/` or `plugins/` calls `ImageMath`, and Pillow's own GIF writer, its only user among the dependencies, takes maxima and multiplies. The fix was merged upstream on 2026-11-27 (python-pillow/Pillow#10641) and no release has it yet; 13.1.0 is planned for 2027-01-02. The owner accepted the risk until then on 2026-12-23, and Dependabot alert 50 is dismissed as not used.
  Next: once 13.1.0 is out, raise the floor in the four requirement files, the pin in `release.yml` and `uv.lock` together.

- [DECIDE] Time-lapse at the speed it was painted: the export spreads the drawing evenly over the film by the length of the lines, so slow and quick strokes look alike. A "real speed" choice needs the time of every change in the recording.
  Next: if wanted, store the capture time with each `Change` and add the choice to the export dialog; recordings made before keep today's spread.
