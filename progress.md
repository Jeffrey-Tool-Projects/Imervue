# progress.md: Imervue

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: S-10, X-9, X-10, X-18).

## Open

- [BLOCKED] Pillow 13.0.0 still has one advisory: GHSA-rr9w-vmjp-9cg9, a crash when `ImageMath` divides `-2147483648` by `-1`. It cannot be reached from here: nothing in `Imervue/` or `plugins/` calls `ImageMath`, and Pillow's own GIF writer, its only user among the dependencies, takes maxima and multiplies. The fix was merged upstream on 2026-11-27 (python-pillow/Pillow#10641) and no release has it yet; 13.1.0 is planned for 2027-01-02. The owner accepted the risk until then on 2026-12-23, and Dependabot alert 50 is dismissed as not used.
  Next: once 13.1.0 is out, raise the floor in the four requirement files, the pin in `release.yml` and `uv.lock` together.
- The five Spanish messages added with U-20261230-01 are not in `Imervue_Plugins` yet, so users of the plugin downloader see them in English.
  Next: once that change is on `dev`, copy `plugins/spanish_translation/` to `languages/spanish_translation/` there and push it to `main`.
