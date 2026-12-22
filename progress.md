# progress.md: Imervue

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: S-10, X-9, X-10, X-18).

## Open

- [BLOCKED] Pillow 13.0.0 still has one advisory without a fixed release: GHSA-rr9w-vmjp-9cg9 (`ImageMath`, denial of service). Nothing in `Imervue/` or `plugins/` calls `ImageMath`.
  Next: when Dependabot or Codacy names a fixed version, raise the floor, the pin in `release.yml` and `uv.lock` together.

- [DECIDE] Time-lapse at the speed it was painted: the export spreads the drawing evenly over the film by the length of the lines, so slow and quick strokes look alike. A "real speed" choice needs the time of every change in the recording.
  Next: if wanted, store the capture time with each `Change` and add the choice to the export dialog; recordings made before keep today's spread.
