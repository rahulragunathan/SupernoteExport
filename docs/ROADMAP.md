# ROADMAP

<!-- Vocabulary: use "Done" (never "Implemented"). Status terms: Done | In Progress | Planned | Blocked. -->

**What's next.** This file holds only work that has not happened yet, at index level. It does
not describe what shipped or how the code works today.

| Looking for | Read |
| ----------- | ---- |
| Detail on an open bug | [KNOWN_ISSUES.md](KNOWN_ISSUES.md) |
| Detail on a candidate enhancement | [ENHANCEMENTS.md](ENHANCEMENTS.md) |
| Detail on an open question | [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) |
| What already shipped | [CHANGELOG.md](../CHANGELOG.md) |
| How the code works now | [README.md](../README.md), [ARCHITECTURE.md](ARCHITECTURE.md), [AGENTS.md](../AGENTS.md) |
| Ideas considered and dropped | "Decisions taken and not taken" in [AGENTS.md](../AGENTS.md) |

The tables below are **pointers, not summaries**: ID, title, rating, link. Nothing is described
twice.

An item's whole life is a move: it enters here and its supporting file together, and on
completion is deleted from both, with the record written into the CHANGELOG release being
prepared, or `[Unreleased]` where none is. An item dropped rather than built moves to
"Decisions taken and not taken". IDs are never reused. Nothing here looks backward: completed
phases are CHANGELOG releases.

**Last Updated**: 2026-12-04 (ENH-13 and ENH-14 added: other model providers, and a Qwen3.8 comparison)

## Status

The tool is in daily use, and no phase is in flight. Most of the serious queue has one cause:
an output file's presence is read as proof of what it holds, which drives KI-01, KI-02, KI-12,
KI-13 and KI-15. UNK-07 is the decision that would let one phase settle all five, and it is the
natural next step.

## Known Issues

Most severe first, and within a severity the most likely first. Both scales and full detail in
[KNOWN_ISSUES.md](KNOWN_ISSUES.md).

| ID | Issue | Likelihood | Severity |
| --- | ----- | ---------- | -------- |
| [KI-01](KNOWN_ISSUES.md#ki-01) | Output names shift between runs, so a note is skipped or written twice | Likely | Critical |
| [KI-12](KNOWN_ISSUES.md#ki-12) | `--no-transcribe --overwrite` destroys existing transcriptions | Likely | Critical |
| [KI-02](KNOWN_ISSUES.md#ki-02) | A stray PDF with no matching `.md` is overwritten without `--overwrite` | Rare | Critical |
| [KI-13](KNOWN_ISSUES.md#ki-13) | An embed-only `.md` counts as converted, so a later transcribing run skips it | Likely | High |
| [KI-15](KNOWN_ISSUES.md#ki-15) | A note edited after conversion is never reconverted | Likely | High |
| [KI-03](KNOWN_ISSUES.md#ki-03) | A dropped page is indistinguishable from a blank page | Rare | High |
| [KI-04](KNOWN_ISSUES.md#ki-04) | A page that hits the token cap is written out as finished | Rare | High |
| [KI-09](KNOWN_ISSUES.md#ki-09) | A missing `[transcribe]` extra fails once per note, after each PDF render | Likely | Medium |
| [KI-06](KNOWN_ISSUES.md#ki-06) | A half-loaded model poisons every later note in the batch | Rare | Medium |
| [KI-07](KNOWN_ISSUES.md#ki-07) | Link-syntax characters in a note name break the Obsidian embed | Rare | Medium |
| [KI-08](KNOWN_ISSUES.md#ki-08) | A page that really starts with a code fence is mangled | Rare | Medium |
| [KI-14](KNOWN_ISSUES.md#ki-14) | Outputs are written mode 0600, ignoring the user's umask | Rare | Medium |
| [KI-16](KNOWN_ISSUES.md#ki-16) | A failing progress callback is recorded as a conversion failure | Rare | Medium |
| [KI-17](KNOWN_ISSUES.md#ki-17) | The writer's atomicity test asserts the opposite of its name | Rare | Medium |
| [KI-18](KNOWN_ISSUES.md#ki-18) | Discovery accepts folders and macOS `._` files as notes | Rare | Medium |
| [KI-10](KNOWN_ISSUES.md#ki-10) | A bad `--input` prints a traceback | Likely | Low |
| [KI-11](KNOWN_ISSUES.md#ki-11) | Indentation on a page's first line is stripped | Rare | Low |

## Enhancements

Highest priority first. Priority definitions and full detail in [ENHANCEMENTS.md](ENHANCEMENTS.md).

| ID | Enhancement | Priority | Effort |
| --- | ----------- | -------- | ------ |
| [ENH-01](ENHANCEMENTS.md#enh-01) | Load each notebook once instead of twice per note | Medium | ~2 hours |
| [ENH-02](ENHANCEMENTS.md#enh-02) | Validate options at the library seam, not just in argparse | Medium | ~3 hours |
| [ENH-03](ENHANCEMENTS.md#enh-03) | Fill the test gaps: failure recovery, CLI exit codes, vector PDF | Medium | ~half a day |
| [ENH-04](ENHANCEMENTS.md#enh-04) | Make the `vlm` eval's cache check honest | Medium | ~2 hours |
| [ENH-05](ENHANCEMENTS.md#enh-05) | Optional YAML front matter for Dataview | Medium | ~half a day |
| [ENH-06](ENHANCEMENTS.md#enh-06) | Stream page images instead of building them all | Medium | ~3 hours |
| [ENH-11](ENHANCEMENTS.md#enh-11) | Run the test suite and lint in CI | Medium | ~2 hours |
| [ENH-12](ENHANCEMENTS.md#enh-12) | Keep the version number in one place | Medium | ~30 minutes |
| [ENH-13](ENHANCEMENTS.md#enh-13) | Transcribe through other model providers, local and cloud | Medium | ~2 days |
| [ENH-14](ENHANCEMENTS.md#enh-14) | Compare Qwen3.8-27B with Qwen3-VL-30B-A3B on real handwriting | Medium | ~half a day |
| [ENH-08](ENHANCEMENTS.md#enh-08) | Model comparison harness over real pages | Low | ~1 day |
| [ENH-09](ENHANCEMENTS.md#enh-09) | Drop the `Operating System :: MacOS` classifier | Low | ~15 minutes |
| [ENH-10](ENHANCEMENTS.md#enh-10) | Share the fixture constants through a test conftest | Low | ~1 hour |

## Open Questions

Decisions first, then verification gaps, then accepted risks. Kind definitions and the
reasoning behind each in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

| ID | Question | Kind |
| --- | -------- | ---- |
| [UNK-07](OPEN_QUESTIONS.md#unk-07) | Should each output record which note and settings produced it? | Decision |
| [UNK-09](OPEN_QUESTIONS.md#unk-09) | Is Dependabot worth keeping without CI or a lockfile? | Decision |
| [UNK-01](OPEN_QUESTIONS.md#unk-01) | Do planned names collide under macOS case and Unicode folding? | Verification |
| [UNK-08](OPEN_QUESTIONS.md#unk-08) | Do bare date-named links resolve to the right file in a vault? | Verification |
| [UNK-10](OPEN_QUESTIONS.md#unk-10) | Does the `[transcribe]` install work on Python 3.14? | Verification |
| [UNK-02](OPEN_QUESTIONS.md#unk-02) | Is a 1.5M-pixel cap safe for models other than Qwen3-VL? | Risk |
| [UNK-03](OPEN_QUESTIONS.md#unk-03) | How stable is the `mlx-vlm` API we call? | Risk |
| [UNK-04](OPEN_QUESTIONS.md#unk-04) | The `.pdf` and `.md` land as two operations, with no `fsync` | Risk |
| [UNK-05](OPEN_QUESTIONS.md#unk-05) | Do users know where their weights actually landed? | Risk |
| [UNK-06](OPEN_QUESTIONS.md#unk-06) | Can two concurrent runs publish a cross-run PDF and Markdown pair? | Risk |
