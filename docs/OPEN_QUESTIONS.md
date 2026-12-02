# Open Questions

Things not yet settled, decisions first. [ROADMAP.md](ROADMAP.md) carries the one-line index;
this file carries the reasoning.

These are not work items. Each is a decision waiting to be made, a gap in what the tests
prove, or a risk knowingly carried. An entry that turns out to describe defined wrong behavior
with a known fix is a bug: move it to [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

Each entry has a stable ID. When one is settled it leaves this file: into the code plus a
CHANGELOG entry if it changed anything, into KNOWN_ISSUES or ENHANCEMENTS if it became work,
or into "Decisions taken and not taken" in [AGENTS.md](../AGENTS.md) if the answer was to do
nothing.

**IDs are assigned in ascending order and never reused**, including after an entry is
deleted. The next free ID is **UNK-11**.

Entries are ordered Decision, then Verification, then Risk, with ties broken by ascending ID.

## Kind

The `project-docs` roadmap check reads these levels from the template bundled with
`project-docs`, refuses any other Kind, and checks that open questions follow this order. This
table is for reading: editing it changes nothing.

| Kind | Means |
| ---- | ----- |
| **Decision** | The code does something defensible, but nobody has chosen whether it is right. Asks for an answer. |
| **Verification** | The behavior is probably correct and nothing proves it. Asks for a test, or a deliberate acceptance. |
| **Risk** | Known, understood, accepted for now. Asks for nothing until circumstances change. |

---

<a id="unk-07"></a>

## UNK-07 — Should each output record which note and settings produced it?

**Kind:** Decision
**Where:** [pipeline.py](../src/supernote_export/pipeline.py) — `if not overwrite and md_path.exists() and pdf_path.exists():`, [writer.py](../src/supernote_export/writer.py) — `def build_markdown(`
**Source:** internal repo review, 2026-12-02

Today an output pair carries no record of where it came from. The skip check reads the
presence of two files as proof that *this* note was converted, with *these* settings, from
*this* revision:

```python
if not overwrite and md_path.exists() and pdf_path.exists():
```

Five known issues come from that one gap. [KI-01](KNOWN_ISSUES.md#ki-01): the files may belong
to a different note. [KI-02](KNOWN_ISSUES.md#ki-02): the PDF may not be ours at all.
[KI-12](KNOWN_ISSUES.md#ki-12) and [KI-13](KNOWN_ISSUES.md#ki-13): the `.md` may or may not hold
a transcription. [KI-15](KNOWN_ISSUES.md#ki-15): the note may have changed since.

The 0.7.0 plan review weighed a manifest and declined it, but only as a fix for the narrow
two-rename gap in [UNK-04](#unk-04). That reasoning still holds for that gap. It did not weigh
the five issues above, which were filed later. This entry reopens the question on that wider
ground.

Three positions:

- **Record nothing; fix each issue locally.** An embed-only check settles KI-13, an mtime
  comparison settles most of KI-15, refusing the flag combination settles KI-12, and refusing a
  lone PDF settles KI-02. No new state. KI-01 stays open, because it needs to know which note
  owns a file.
- **Record provenance inside the `.md`.** A small block (front matter or a trailing HTML
  comment) naming the source note's relative path, its mtime and size, whether it was
  transcribed, the model, and the tool version. It lands in the same atomic rename as the
  Markdown, so no separate state file can drift from it. Costs: the skip check must read the
  head of each `.md`, and a user who edits the note in Obsidian can delete the block. Pairs with
  [ENH-05](ENHANCEMENTS.md#enh-05).
- **Keep a manifest per output folder.** One file mapping each source note to its output name
  and metadata. Fast to read, and the natural home for the KI-01 mapping. Costs: its own atomic
  write, a migration for output already on disk, and two concurrent runs racing on it
  ([UNK-06](#unk-06)).

Either recording option also touches a named invariant. *Naming is worked out, never looked
up* forbids probing the disk during allocation. Fixing KI-01 means consulting existing
assignments *before* allocating, so the invariant would need rewording, deliberately.

**What Settles It:** a choice among the three, recorded in [AGENTS.md](../AGENTS.md). If either
recording option wins, KI-01, KI-02, KI-12, KI-13 and KI-15 become one phase. If "record
nothing" wins, the four local fixes are bounded work, and KI-01 needs its own answer.

---

<a id="unk-09"></a>

## UNK-09 — Is Dependabot worth keeping without CI or a lockfile?

**Kind:** Decision
**Where:** [dependabot.yml](../.github/dependabot.yml) — `interval: "weekly"`
**Source:** internal repo review, 2026-12-02

`.github/dependabot.yml` asks for weekly pip updates from the repository root. The manifests
there are `pyproject.toml`, which sets floors only (`supernotelib>=0.6.0`, `Pillow>=10.0.0`,
`mlx-vlm>=0.1.12`), and two requirements files that hold nothing but `-e .` pointers. There is
no lockfile.

With floors only, every new release already satisfies the range. So Dependabot may have
nothing to propose. If it proposes raising floors instead, each pull request arrives with no CI
run to test it ([ENH-11](ENHANCEMENTS.md#enh-11)). Which of the two happens has not been
observed. The file also still carries the GitHub template's comment header.

**What Settles It:** decide what Dependabot is for. Either remove it, or keep it with a job it
can do: pair it with CI and a lockfile, so a Dependabot pull request means "the locked set
moved and the suite still passes", and add the `github-actions` ecosystem once a workflow
exists. Watching it for a few weeks first would show which behavior the current file produces.

---

<a id="unk-01"></a>

## UNK-01 — Do planned names collide under macOS case and Unicode folding?

**Kind:** Verification
**Where:** [naming.py](../src/supernote_export/naming.py) — `def allocate(`
**Source:** gpt-5.6-sol — full-codebase review

`plan_output_names` tracks taken names in a `set[str]` and compares them as raw Python strings:

```python
def allocate(out_dir: str, base: str) -> str:
    used = taken.setdefault(out_dir, set())
    name = base
    occurrence = 1
    while name in used:
        occurrence += 1
        name = f"{base}-{occurrence}"
    used.add(name)
    return name
```

macOS ignores case and normalizes Unicode, so two names the allocator treats as distinct
(`Meeting` and `meeting`, or one accented word in NFC and NFD) can name one file on disk. The
second note would then overwrite the first.

The same two source notes cannot sit in one folder on an APFS volume either, which is why this
has never been observed. It would matter on a case-sensitive volume feeding output to a
case-insensitive one, or on a network share.

**What Settles It:** a test that plans two names differing only by case, and two differing only
by Unicode normalization, and asserts what the allocator does. Then either accept the result
deliberately or fold the comparison: `casefold()` plus `unicodedata.normalize("NFC", …)` on the
key, keeping the original string as the name.

---

<a id="unk-08"></a>

## UNK-08 — Do bare date-named links resolve to the right file in a vault?

**Kind:** Verification
**Where:** [writer.py](../src/supernote_export/writer.py) — `embed = f"![[{pdf_filename}]]`, [naming.py](../src/supernote_export/naming.py) — `def derive_name(`
**Source:** internal repo review, 2026-12-02

The embed names the PDF by file name alone, with no folder:

```python
embed = f"![[{pdf_filename}]]\n"
```

The tool mirrors the input tree, and timestamp stems become dates, so one vault soon holds many
files with the same name: `Meetings/2025-08-17.pdf`, `Projects/2025-08-17.pdf`, and so on. Two
things are unverified:

- **The embed.** Does `![[2025-08-17.pdf]]` in `Meetings/2025-08-17.md` always open
  `Meetings/2025-08-17.pdf`, or can Obsidian pick a same-named PDF from another folder? If
  Obsidian prefers the linking note's own folder, all is well; if it picks by some other rule,
  a note can silently embed the wrong original.
- **Daily notes.** Many vaults name daily notes `YYYY-MM-DD.md`. Every converted note from that
  day then shares a base name with the daily note, and an existing `[[2025-08-17]]` link may
  now be ambiguous or resolve to a converted note.

**What Settles It:** a manual check in a scratch vault holding two folders with a same-named
pair each, plus a daily note of the same date. If both resolve correctly, record the result in
the README and close this. If not, the options are a folder-relative Markdown link (no inline
preview, the same trade-off as [KI-07](KNOWN_ISSUES.md#ki-07)) or an opt-in name prefix.

---

<a id="unk-10"></a>

## UNK-10 — Does the `[transcribe]` install work on Python 3.14?

**Kind:** Verification
**Where:** [pyproject.toml](../pyproject.toml) — `requires-python = ">=3.10"`
**Source:** internal repo review, 2026-12-02 (replaces KI-05)

The docs used to say 3.14 does not work because the dependencies have no wheels for it, and
KI-05 proposed capping `requires-python` below 3.14. That premise is out of date. On
2026-12-02:

- The base install (`supernotelib` 0.7.3, `Pillow` 13.0.0) installed on Python 3.14 on Linux,
  converted the fixture, and passed the default suite: 48 passed.
- A wheels-only resolution of `mlx-vlm>=0.1.12` for macOS 15 on Apple Silicon, Python 3.14,
  succeeds with `mlx` 0.32.5 and `mlx-vlm` 0.8.2: the same set it picks for 3.13.

What is not proven is an actual install and a transcription run on a Mac under 3.14. A cap
below 3.14 would now block an install that very likely works, so KI-05's fix was withdrawn
rather than applied.

**What Settles It:** on an Apple Silicon Mac, create a 3.14 environment, install
`.[dev,transcribe]`, and run `pytest` and `pytest -m vlm`. If both pass, update the Python lines
in [README.md](../README.md) and [AGENTS.md](../AGENTS.md) and close this. If either fails,
file a known issue naming the failing dependency. [ENH-11](ENHANCEMENTS.md#enh-11) would keep
the base half proven on every push.

---

<a id="unk-02"></a>

## UNK-02 — Is a 1.5M-pixel cap safe for models other than Qwen3-VL?

**Kind:** Risk
**Where:** [convert.py](../src/supernote_export/convert.py) — `DEFAULT_MAX_PIXELS = 1_500_000`

The cap protects against an empty generation from the model. Why it is 1.5M, why the number is
hard-coded rather than read from model metadata, and the measurements behind it are the
standing rule, and they live in *Key invariants* in [AGENTS.md](../AGENTS.md). This entry is
only about what that rule does not cover.

It was measured against one model. Another `--model` may have a different cliff, and nothing
checks at run time. The `vlm` eval covers only the default model, and only when it is cached.
So silent empty output on an untested model-and-cap combination is possible today, with
`--max-pixels` as the manual control.

Accepted on two grounds. The archival PDF is rendered separately at full resolution, so nothing
is lost whatever the model does. And when *every* page comes back empty the result is an
embed-only `.md`, which is obvious on opening the note. That second ground is narrower than it
looks: a cap that is wrong for a model need not fail every page, and a single dropped page is
silent, which is [KI-03](KNOWN_ISSUES.md#ki-03).

**What Settles It:** nothing, until the default model changes or someone reports empty output
on a different `--model`. Then a per-model sweep is the answer, which is the measurement side
of [ENH-08](ENHANCEMENTS.md#enh-08).

---

<a id="unk-03"></a>

## UNK-03 — How stable is the `mlx-vlm` API we call?

**Kind:** Risk
**Where:** [transcribe.py](../src/supernote_export/transcribe.py) — `from mlx_vlm import generate`, [pyproject.toml](../pyproject.toml) — `mlx-vlm>=0.1.12`

`MlxVlmTranscriber` calls `load`, `load_config`, `apply_chat_template` and `generate`. Those
were written against mlx-vlm 0.6.5 and last confirmed on 0.6.10. On 2026-12-02 a fresh resolve
picks 0.8.2, which nobody has run this code against. `pyproject.toml` requires only
`mlx-vlm>=0.1.12`, so any release can arrive on a new install.

The API does not always mean what it appears to: `load(**kwargs)` does not pass processor
arguments through, because mlx-vlm rebuilds the image processor from
`preprocessor_config.json` and discards them. That is why the pixel cap is applied before the
transcriber sees an image.

Accepted because the surface is small and isolated. Every call sits in one class in one file,
so a break stays inside `transcribe.py`, and the `Transcriber` protocol means the rest of the
pipeline does not move.

**What Settles It:** a break in a real run, or a decision to lock dependencies. The `vlm` eval
is the detector, and it is opt-in, so a break will show up in a real run first. A lockfile
([ENH-11](ENHANCEMENTS.md#enh-11)) would turn "whatever is newest" into "the set last tested".
Running `pytest -m vlm` against 0.8.2 is the cheap next step.

---

<a id="unk-04"></a>

## UNK-04 — The `.pdf` and `.md` land as two operations, with no `fsync`

**Kind:** Risk
**Where:** [writer.py](../src/supernote_export/writer.py) — `def write_note_outputs(`

`write_note_outputs` stages both files under unique temporary names and renames them into
place:

```python
staged.append((_stage(pdf_path, pdf_bytes), pdf_path))
staged.append((_stage(md_path, markdown.encode("utf-8")), md_path))
for tmp, final in staged:
    os.replace(tmp, final)
```

[ARCHITECTURE.md](ARCHITECTURE.md) describes what that guarantees and its two limits: no
`fsync`, and the two renames are not one transaction. This entry is about why those limits are
carried rather than closed.

The consequence that matters: an interrupted `--overwrite` can leave a new PDF beside the old
Markdown. Both files then exist, so the next run skips the note and the mismatch persists.

For this gap alone, a manifest was weighed in the 0.7.0 plan review and declined: a state
file, its own staging problem, and a migration for output on disk, all for a window of two
renames that has never been observed. The window is two `os.replace` calls on files already
written, and the damage is a stale `.md` next to a fresh `.pdf`, recoverable with
`--overwrite`. [UNK-07](#unk-07) reopens the wider question of recording provenance, for
reasons this gap does not supply.

**What Settles It:** a report of the mismatch actually happening, a change that puts real work
between the two renames, or a decision on [UNK-07](#unk-07) that records provenance anyway, in
which case the record can mark an incomplete pair for free.

---

<a id="unk-05"></a>

## UNK-05 — Do users know where their weights actually landed?

**Kind:** Risk
**Where:** [transcribe.py](../src/supernote_export/transcribe.py) — `sets no environment variables of`

The tool sets no environment variables, so weights go wherever Hugging Face caches them:
`~/.cache/huggingface` unless the user exports `HF_HOME`. That is the right behavior (forcing a
location was tried and removed), but it is silent.

Someone who keeps models in `~/Local-Models` and never exported `HF_HOME` quietly gets a second
copy under the default cache. Hugging Face reads `HF_HOME` (or the narrower `HF_HUB_CACHE`) and
never searches for an existing tree, so weights under a path the variables do not name are
invisible to it.

The cost is disk space and a download, not correctness, which is why there is no run-time
check. `hf cache scan` lists what is where, and `hf cache delete` reclaims duplicates.

**What Settles It:** nothing, unless the download becomes a common complaint. Then the answer
is one line in the CLI's first-run output naming the resolved cache path, not a variable the
tool sets.

---

<a id="unk-06"></a>

## UNK-06 — Can two concurrent runs publish a cross-run PDF and Markdown pair?

**Kind:** Risk
**Where:** [writer.py](../src/supernote_export/writer.py) — `def _stage(`
**Source:** gpt-5.6-sol — repo review, 2026-09-01

Staging under unique temporary names solves one concurrency problem: two runs over the same
output folder cannot write to, or clean up, each other's scratch file. The comment in `_stage`
says exactly that, and it is true.

It does not make the *pair* atomic. Two runs converting the same note interleave four renames
over two final paths, and nothing orders them. One run's PDF can end up beside the other run's
Markdown. If both runs saw the same source note the two are identical and the interleaving is
harmless; if one run used a different `--max-pixels` or `--model`, they are not.

There is no lock, no generation marker, and no test covering two processes.

Accepted because the tool is run by hand, one invocation at a time. The risk arrives with a
scheduled run, or anyone running two terminal windows at once. (Watch mode would bring it too,
and is declined; see [AGENTS.md](../AGENTS.md).)

**What Settles It:** a decision that concurrent runs are supported, which means a per-output
lock or a generation id and a test that runs two processes; or a decision that they are not,
which means saying so in the README and failing fast on a detectable second run. A provenance
record from [UNK-07](#unk-07) could carry the generation id.
