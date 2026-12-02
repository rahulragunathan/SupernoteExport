# Known Issues

Open defects, most severe first. [ROADMAP.md](ROADMAP.md) carries the one-line index; this
file carries enough detail to pick an item up without digging.

Each entry has a stable ID. Use it in branch names (`bugfix/ki-02-<slug>`) and in the
CHANGELOG entry that closes it. How an entry enters and closes is in [ROADMAP.md](ROADMAP.md).

**IDs are assigned in ascending order and never reused**, including after an entry is
deleted. The next free ID is **KI-19**.

Entries are ordered by severity, then by likelihood, then by ascending ID.

Every entry that does not need the model was reproduced on 0.7.4 on 2026-12-02, and its
**Steps To Reproduce** record what was observed. [KI-03](#ki-03) and [KI-04](#ki-04) need the
real model, so their steps are marked `predicted, not run`.

The `project-docs` roadmap check reads the Severity, Likelihood, Path and Area levels from the
template bundled with `project-docs`. The tables below are for reading: editing them changes
nothing. Severity and Likelihood are required, and ROADMAP mirrors them. Path and Area are
optional; the check validates them when present, and ROADMAP does not mirror them.

**Steps To Reproduce** say how to make the defect happen, from a clean start. **Example
Scenario** says why it matters, in this project's own terms.

## Severity

| Level | Means |
| ----- | ----- |
| **Critical** | Loses or corrupts data, or sends wrong information to real recipients. |
| **High** | Silently produces a wrong result, or reports success without doing the work. |
| **Medium** | Wrong under conditions the operator can notice or work around. |
| **Low** | Cosmetic, or wrong in a field nothing consumes. |

**Severity is the consequence if it fires, and nothing about how often.**

## Likelihood

| Level | Means |
| ----- | ----- |
| **Almost Always** | Anyone following the documented workflow hits it. |
| **Likely** | Hit whenever a common condition holds: a second machine, an overlapping run, a particular option. |
| **Rare** | Needs an unusual trigger, or only bites in combination with another failure. |

## Path

| Level | Means |
| ----- | ----- |
| **Happy Path** | The documented workflow, run normally, with ordinary inputs. |
| **Unusual Input** | Odd but legal data: strange names, exotic formats, a rarely used option. |
| **External Interference** | Another process or user writing the same files, a crash or kill mid-run, a filesystem quirk. |

## Area

| Level | Means |
| ----- | ----- |
| **Code** | The defect is in code that runs. |
| **Docs** | The defect is in prose: a README, a comment. |
| **Tests** | The defect is in a test or its fixture. |

---

<a id="ki-01"></a>

## KI-01 — Output names shift between runs, so a note is skipped or written twice

**Severity:** Critical
**Likelihood:** Likely
**Path:** Happy Path
**Area:** Code
**Where:** [pipeline.py](../src/supernote_export/pipeline.py) — `planned = plan_output_names(`, [naming.py](../src/supernote_export/naming.py) — `def plan_output_names(`
**Source:** internal `/code-review high`, gpt-5.6-sol, gemini-3.1-pro-high — repo review, 2026-08-10
**Reconfirmed:** gpt-5.6-sol — repo review, 2026-09-01

### What Happens

`plan_output_names` works out names from the notes in **one batch**. It never reads the
output folder, so a run over a different set of notes hands out different names for the same
files.

```python
notes = discover_notes(input_path)
planned = plan_output_names([(note, output_root / subdir) for note, subdir in notes])
total = len(planned)

summary = Summary()
for index, (note_path, out_dir, name) in enumerate(planned, start=1):
    md_path = out_dir / f"{name}.md"
    pdf_path = out_dir / f"{name}.pdf"
```

`pipeline.run` then treats the planned name as a stable identity: it decides whether a note
was already converted by asking whether `<name>.md` and `<name>.pdf` exist. The name is
per-run; the skip check assumes it is per-note.

The two-pass reservation added in 0.7.0 does not help. It makes names stable *within* a run,
which is a different property.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4, with a fake transcriber that writes the source file name.

1. Copy the fixture three times into an input folder as `20250817_090000.note`,
   `20250817_120000.note` and `20250817_150000.note`. Run the tool.
2. Result: `2025-08-17.md` holds the 09:00 note, `2025-08-17-2.md` the 12:00 note, and
   `2025-08-17-3.md` the 15:00 note. Correct.
3. Delete `20250817_090000.note` from the input, as if it were deleted on the device. Run
   again.
4. Observed: `0 converted, 2 skipped`. The 12:00 note now plans to `2025-08-17`, which exists,
   so it is skipped; that file still holds the deleted 09:00 note. The 15:00 note plans to
   `2025-08-17-2`, which holds the 12:00 note. `2025-08-17-3.md` is an orphan. Expected: two
   outputs, each holding its own note.

### Example Scenario

You write two notes on 17 August. Only the later one has synced when you first run the tool,
so it converts to `2025-08-17.md`. The earlier note syncs the next day. It sorts first in
`discover_notes`, so it claims `2025-08-17`, the name the other note already owns on disk.
The tool sees both outputs present, reports the note as skipped, and never converts it. The
later note is converted again as `2025-08-17-2`, so it now sits in the vault twice.

The harm grows once you annotate the Markdown in Obsidian. A later `--overwrite` writes each
note into the slot the shifted plan gives it, replacing your annotated file with a different
note's transcription.

### Notes For A Fix

Two directions, and they are not equivalent:

- **Keep a record in the output folder** of which source note owns which output name, and
  consult it before allocating. Names stay human-readable and existing output keeps working,
  but the tool gains state it has to keep honest.
- **Derive the name from something inside the note that never changes.** A note then always
  lands on the same name whatever else is in the batch. This is the property the skip check
  already assumes, but it changes what an output file is called.

Both change the meaning of an output name and both need a decision about output already on
disk, so this needs its own phase. Where the record lives is [UNK-07](OPEN_QUESTIONS.md#unk-07).

Constraints to preserve: naming must stay reproducible without reading the disk for the
*allocation* itself (see the invariant in [AGENTS.md](../AGENTS.md)); the two-pass reservation
that keeps device-chosen stems safe must survive; and `tests/test_naming.py` pins the current
allocation order.

Related: [KI-02](#ki-02) is the other half of the skip check trusting a signal that does not
mean what it assumes. [KI-07](#ki-07) changes the same code if names are ever sanitized.

---

<a id="ki-12"></a>

## KI-12 — `--no-transcribe --overwrite` destroys existing transcriptions

**Severity:** Critical
**Likelihood:** Likely
**Path:** Unusual Input
**Area:** Code
**Where:** [pipeline.py](../src/supernote_export/pipeline.py) — `transcription = ""`, [writer.py](../src/supernote_export/writer.py) — `def build_markdown(`
**Source:** internal /code-review high — repo review, 2026-09-01

### What Happens

`transcription` starts empty and is filled only when a transcriber was supplied:

```python
transcription = ""
if transcriber is not None:
    images = convert.note_to_page_images(note_path, max_pixels=max_pixels)
    transcription = transcriber.transcribe_pages(images)

markdown = build_markdown(transcription, f"{name}.pdf")
write_note_outputs(out_dir, name, pdf_bytes, markdown)
```

With `--no-transcribe` there is no transcriber, so `build_markdown` returns the embed alone.
`write_note_outputs` then renames that over whatever `<name>.md` held before. Add
`--overwrite` and the skip check never runs, so the run rewrites every note it finds.

The transcription exists nowhere else. The PDF holds the handwriting as an image, not as text,
so nothing can rebuild it short of transcribing the note again.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Convert one note with a transcriber. The `.md` starts `# Real transcription`.
2. Run again over the same folder with `transcriber=None, overwrite=True` (the library form of
   `--no-transcribe --overwrite`).
3. Observed: the `.md` is now `![[2025-08-17.pdf]]\n`, and the run reports the note converted.
   Expected: the transcription survives, or the run refuses.

### Example Scenario

You transcribed a folder of 40 meeting notes last month. Today you add a few notes and want
the PDFs refreshed quickly, so you run with `--no-transcribe --overwrite` to skip the slow
model pass. Every one of the 40 `.md` files is replaced with a single line, `![[<name>.pdf]]`.
The run prints "40 converted" and exits zero.

### Notes For A Fix

The root cause is that `--no-transcribe` means "produce a Markdown file with no
transcription" rather than "do not touch the transcription". Options, in increasing cost:

- **Refuse the combination.** `cli.main` rejects `--no-transcribe --overwrite` together and
  says why. Cheapest, and it forbids a case someone may legitimately want.
- **Never shrink a `.md`.** When not transcribing, and an existing `.md` already has a body
  above the embed, keep that body and rewrite only the embed line.
- **Record how each `.md` was produced** and refuse to replace a transcribed file with an
  untranscribed one. That is [UNK-07](OPEN_QUESTIONS.md#unk-07), which would also settle
  [KI-13](#ki-13) and [KI-15](#ki-15).

Constraint: `build_markdown` is a pure function with unit tests in `tests/test_writer.py`, and
keeping it pure is worth something. If it must consider existing content, pass that content in
rather than letting it read the disk.

Related: [KI-13](#ki-13) is the same confusion in the other direction.

---

<a id="ki-02"></a>

## KI-02 — A stray PDF with no matching `.md` is overwritten without `--overwrite`

**Severity:** Critical
**Likelihood:** Rare
**Path:** External Interference
**Area:** Code
**Where:** [pipeline.py](../src/supernote_export/pipeline.py) — `if not overwrite and md_path.exists() and pdf_path.exists():`
**Source:** internal `/code-review high`, gpt-5.6-sol, gemini-3.1-pro-high — repo review, 2026-08-10

### What Happens

The skip branch asks whether **both** outputs exist. A lone `.pdf` falls through to
`write_note_outputs`, which replaces it.

```python
# Both files must be there. A surviving .md whose .pdf is gone would
# otherwise be skipped forever behind a broken embed.
if not overwrite and md_path.exists() and pdf_path.exists():
    if on_progress is not None:
        on_progress(index, total, note_path, "skip")
    summary.skipped.append(md_path)
    continue
```

Requiring both files is right for the case it was written for: a half-written pair should be
rebuilt. It also means a PDF that came from somewhere else is destroyed, with no
`--overwrite` and no warning.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Create an output folder holding `2025-08-17.pdf` with the bytes `%PDF-1.4 MY SCAN`, and no
   `.md`.
2. Convert `20250817_120000.note` into that folder, without `--overwrite`.
3. Observed: `1 converted`, and `2025-08-17.pdf` now holds the rendered note. Expected: the
   unrelated PDF is left alone, or the note is refused with a message.

### Example Scenario

Your Obsidian vault already holds `Notes/Meetings/2025-08-17.pdf`, a scan you filed there by
hand months ago. You convert a Supernote note captured on 17 August into the same folder.
There is no `2025-08-17.md`, so the note is not skipped. The run writes a new
`2025-08-17.pdf` over your scan, reports one note converted, and exits zero.

### Notes For A Fix

Decide what a lone PDF means. Two defensible answers:

- **Treat it as a half-written output and rebuild it.** That is today's behavior; the fix
  would be to document it in the README rather than change the code.
- **Refuse to touch a PDF that has no matching `.md` unless `--overwrite` is passed**, and
  record the note under `Summary.failed` with a message naming the file.

The second is safer in a shared vault, which is the documented use. It also keeps the
"a file that exists was written in full" invariant intact, because the refusal happens before
any staging. A provenance record ([UNK-07](OPEN_QUESTIONS.md#unk-07)) would let the tool tell
its own half-written PDF from a stranger's.

Related: [KI-01](#ki-01).

---

<a id="ki-13"></a>

## KI-13 — An embed-only `.md` counts as converted, so a later transcribing run skips it

**Severity:** High
**Likelihood:** Likely
**Path:** Unusual Input
**Area:** Code
**Where:** [pipeline.py](../src/supernote_export/pipeline.py) — `if not overwrite and md_path.exists() and pdf_path.exists():`
**Source:** internal /code-review high — repo review, 2026-09-01

### What Happens

The skip check asks only whether both files exist:

```python
if not overwrite and md_path.exists() and pdf_path.exists():
    if on_progress is not None:
        on_progress(index, total, note_path, "skip")
    summary.skipped.append(md_path)
    continue
```

A `--no-transcribe` run writes both files, so the pair looks complete. The `.md` holds only
the embed. A later run *with* a model sees both files present and skips the note. The
transcription never happens, and the run reports success.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Convert one note with `transcriber=None`. Result: `1 converted`, `.md` is embed-only.
2. Run again over the same folder with a transcriber.
3. Observed: `0 converted, 1 skipped`, and the `.md` is still `![[2025-08-17.pdf]]\n`.
   Expected: the note is transcribed.

### Example Scenario

You convert a folder with `--no-transcribe` because you want the PDFs in your vault straight
away and the model pass is slow. Later you run the tool without the flag to fill in the
transcriptions. It prints "Skipping" for every note and reports
"0 converted, 40 skipped, 0 failed", exit code 0. Nothing was transcribed and nothing said so.

The workaround is `--overwrite`, which then triggers [KI-12](#ki-12) if any note in the folder
*was* already transcribed.

### Notes For A Fix

Presence is the wrong signal. The skip check needs to know *what* the existing `.md` holds.
The cheapest honest version: when a transcriber is supplied, do not skip a `.md` whose body is
only the embed. That file demonstrably has no transcription, and `build_markdown`'s output
format makes it a one-line check.

The general fix records how each output was produced, which is
[UNK-07](OPEN_QUESTIONS.md#unk-07), and also settles [KI-12](#ki-12) and [KI-15](#ki-15).

Constraint: whatever is added must keep the property that a file which exists was written in
full, and must not make the common case (everything already converted) read every `.md` on
disk when nothing has changed.

---

<a id="ki-15"></a>

## KI-15 — A note edited after conversion is never reconverted

**Severity:** High
**Likelihood:** Likely
**Path:** Happy Path
**Area:** Code
**Where:** [pipeline.py](../src/supernote_export/pipeline.py) — `if not overwrite and md_path.exists() and pdf_path.exists():`
**Source:** gpt-5.6-sol — repo review, 2026-09-01

### What Happens

The skip check compares nothing about the source note: not its modification time, not its
size, not a hash. Completion is represented purely by two output paths existing. So a note you
keep writing in goes on producing the output it produced the first time.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Convert one note with a transcriber.
2. Move the note's modification time an hour forward, as an edit on the device would.
3. Run again over the same folder.
4. Observed: `0 converted, 1 skipped`. Expected: the note is converted again, because its
   source is newer than its outputs.

### Example Scenario

You convert a running project notebook on Monday. Over the week you add six pages to it on the
device. On Friday you run the tool over the same folder. It prints
`[1/1] Skipping Project.note (exists)` and exits zero. Your vault still holds Monday's PDF and
Monday's transcription, and nothing says the note has moved on.

`--overwrite` fixes it, at the cost of converting and transcribing the whole folder again, and
of triggering [KI-12](#ki-12) if any note in that folder is embed-only.

### Notes For A Fix

Comparing the note's modification time against the output's is the obvious move and nearly
free, since both stats are cheap. It is not airtight: a cloud-synced file's mtime is set by the
sync client and can go backwards, so treat "source newer than output" as the trigger rather
than demanding equality.

A content hash is exact and costs a full read of every note on every run, which is the
expensive part on a synced folder (see [ENH-01](ENHANCEMENTS.md#enh-01)). Recording the hash or
mtime at write time ([UNK-07](OPEN_QUESTIONS.md#unk-07)) gets the accuracy without the reread,
and settles [KI-12](#ki-12) and [KI-13](#ki-13) at the same time.

**Rating note:** raised from Medium to High on 2026-12-02. The earlier rating rested on the
run printing "Skipping" for the note. In a batch of a hundred notes, a hundred identical
"Skipping (exists)" lines do not single out the one that is stale, and "skipped" reads as
"already up to date". That is a report of success without doing the work, which is the High
definition. Editing a notebook after its first export is ordinary use, so it is Likely.

---

<a id="ki-03"></a>

## KI-03 — A dropped page is indistinguishable from a blank page

**Severity:** High
**Likelihood:** Rare
**Path:** Happy Path
**Area:** Code
**Where:** [transcribe.py](../src/supernote_export/transcribe.py) — `continue  # blank page`
**Source:** internal `/code-review high`, gpt-5.6-sol, gemini-3.1-pro-high — repo review, 2026-08-10
**Reconfirmed:** gpt-5.6-sol — repo review, 2026-09-01

### What Happens

The model sometimes returns nothing for a page that has ink on it. `assemble_transcription`
cannot tell that apart from a page that really was blank, so it drops both.

```python
blocks: list[str] = []
for index, text in enumerate(pages):
    body = text.strip()
    if not body:
        continue  # blank page: dropped, but its number is still used up
    if page_markers == "page-numbers":
        blocks.append(f"## Page {index + 1}\n\n{body}")
    else:
        blocks.append(body)
```

With `--page-markers page-numbers` the gap in the headings looks exactly like a page that was
blank on purpose. With any other marker there is no trace at all.

When *every* page comes back empty the result is a `.md` holding only the embed, and the run
still reports success. That is the signature of the resolution cliff, which is why the
`--max-pixels` cap exists. See [UNK-02](OPEN_QUESTIONS.md#unk-02).

### Steps To Reproduce

`predicted, not run`: it needs the real model to return an empty generation for an inked page.

1. Transcribe a note whose page 2 has handwriting, with a model and cap that return an empty
   string for that page (for example `--max-pixels 2500000` on the default model).
2. Expected observation: the `.md` has no text for page 2, no warning is printed, and the
   summary counts the note as converted.

### Example Scenario

A twelve-page meeting note transcribes cleanly except page 7, where the model returns an empty
string. The Markdown runs `## Page 6`, `## Page 8`. Nothing failed, nothing was logged, and the
summary says one note converted. You only find out by reading the embedded PDF.

### Notes For A Fix

The model's own output cannot report this: an empty generation is exactly the failure. The
rendered page is the one place that knows whether a page has ink on it, so the signal belongs
in `convert.note_to_page_images`, which can return, beside each image, whether the page
carries handwriting.

That is harder than it sounds. "Any pixel differs from the background" is not the test,
because a page can carry a template (ruled lines, a grid, a planner layout) that renders into
the image and is not handwriting. `supernotelib` exposes the layers, so the honest version
reads the ink layer rather than the composed image.

`assemble_transcription` can then mark a page that had ink but produced nothing. Whether that
is a warning or a per-note failure is the same decision as [KI-04](#ki-04); fix the two
together.

Constraint: `assemble_transcription` is a pure function with unit tests
(`tests/test_transcribe.py`), and its page-numbering rule (blank pages dropped, their numbers
used up) must survive, because the headings line up with the PDF.

---

<a id="ki-04"></a>

## KI-04 — A page that hits the token cap is written out as finished

**Severity:** High
**Likelihood:** Rare
**Path:** Happy Path
**Area:** Code
**Where:** [transcribe.py](../src/supernote_export/transcribe.py) — `max_tokens=self.max_tokens,`
**Source:** internal `/code-review high`, gpt-5.6-sol, gemini-3.1-pro-high — repo review, 2026-08-10
**Reconfirmed:** gpt-5.6-sol — repo review, 2026-09-01

### What Happens

`_transcribe_one` stops generating at `max_tokens` (4,096 by default) and keeps only the text.
`mlx-vlm` reports `finish_reason == "length"` when it hits that cap, and the value is discarded
with the rest of the result object.

```python
result = generate(
    self._model,
    self._processor,
    formatted,
    image=[image_path],
    max_tokens=self.max_tokens,
    verbose=False,
)
text = getattr(result, "text", result)
return _strip_code_fence(str(text))
```

A dense page is cut off mid-sentence and written into the note as though it were complete.
`max_tokens` is not a CLI flag, so the user cannot raise it either.

### Steps To Reproduce

`predicted, not run`: it needs the real model and a page long enough to pass 4,096 tokens.

1. Transcribe a page of small, dense handwriting with a table.
2. Expected observation: the transcription stops partway through the table, no warning is
   printed, and the note is counted as converted.

### Example Scenario

A page of small handwriting with a table runs past 4,096 tokens. The transcription stops
halfway through the table. The `.md` shows a partial row, then the next page's heading. The
summary reports the note converted.

### Notes For A Fix

The value is already in hand: `getattr(result, "finish_reason", None)`. Two options:

- **Raise**, so `pipeline.run` records the note under `Summary.failed` and the CLI exits
  non-zero. Loud, and it costs the whole note for one page.
- **Keep the partial text and warn.** This fits how the tool treats a lossy transcription
  (the embedded PDF is the source of truth), but `on_progress` today carries only `"convert"`
  and `"skip"` and is called *before* the slow work. A warning needs a third status, a second
  call after transcription, and a branch in `cli._print_progress`. Widen the
  `ProgressCallback` contract and its comment in `pipeline.py` at the same time.

Whichever is chosen should match [KI-03](#ki-03), so the two silent-failure paths report the
same way.

Constraint: `_transcribe_one` runs once per page inside a `TemporaryDirectory` block; a raise
must not leak the scratch files, which the `with` block already handles.

---

<a id="ki-09"></a>

## KI-09 — A missing `[transcribe]` extra fails once per note, after each PDF render

**Severity:** Medium
**Likelihood:** Likely
**Path:** Happy Path
**Area:** Code
**Where:** [cli.py](../src/supernote_export/cli.py) — `transcriber = MlxVlmTranscriber(`
**Source:** gpt-5.6-sol — full-codebase review

### What Happens

The CLI builds a transcriber whenever `--no-transcribe` is absent, but MLX is imported lazily
inside the transcriber's methods, so nothing checks that `mlx-vlm` is installed until the
first page of the first note.

```python
transcriber = None
if not args.no_transcribe:
    # Imported here so a --no-transcribe run never loads MLX.
    from .transcribe import MlxVlmTranscriber

    transcriber = MlxVlmTranscriber(model=args.model, page_markers=args.page_markers)
```

By then `pipeline.run` has already rendered that note's PDF. The `ModuleNotFoundError` is
caught per note, so the batch continues and repeats the whole cycle for every note.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Install the base package only (`pip install -e .`, no `[transcribe]`).
2. Run the README's usage example over a folder, without `--no-transcribe`.
3. Observed: `[1/1] Converting …`, then `FAILED …: ModuleNotFoundError("No module named
   'mlx_vlm'")`, exit code 1. The install command that fixes it is never mentioned.

### Example Scenario

Someone follows the README's first install line, which is the PDF-only one, then copies the
usage example below it. The tool renders forty PDFs, throws all forty away, and prints forty
identical `ModuleNotFoundError` lines.

A model id with a typo in `--model` fails the same way, once per note, after each PDF render
(`predicted, not run`).

### Notes For A Fix

Check once in `cli.main`, before `run` is called, and exit with a message naming the install
command and `--no-transcribe`. `importlib.util.find_spec("mlx_vlm")` does this without
importing MLX, which keeps the lazy-import invariant intact.

A bad `--model` is harder to catch early without loading the model, which costs tens of
gigabytes of memory even when every note would be skipped. One option: on the first load
failure, stop transcribing for the rest of the batch and say why.

Constraint: the check belongs in `cli.py`, not in `transcribe.py`. A library caller that
supplies its own `Transcriber` must not be forced to have MLX installed.

---

<a id="ki-06"></a>

## KI-06 — A half-loaded model poisons every later note in the batch

**Severity:** Medium
**Likelihood:** Rare
**Path:** External Interference
**Area:** Code
**Where:** [transcribe.py](../src/supernote_export/transcribe.py) — `def _ensure_loaded(`
**Source:** gpt-5.6-sol — full-codebase review

### What Happens

`_ensure_loaded` guards on `self._model` but assigns it before the load finishes.

```python
def _ensure_loaded(self) -> None:
    if self._model is None:
        from mlx_vlm import load
        from mlx_vlm.utils import load_config

        self._model, self._processor = load(self.model_name)
        self._config = load_config(self.model_name)
```

If `load_config` raises, `self._model` is already set and `self._config` is still `None`. The
per-note handler in `pipeline.run` records the error and carries on. Every later note passes
the `is None` guard, skips loading, and fails inside `apply_chat_template` with an error that
says nothing about the real cause.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4, with stub `mlx_vlm` modules whose `load_config` raises.

1. Put two notes in the input folder and run with `MlxVlmTranscriber()`.
2. Observed: note 1 fails with `ValueError('truncated config.json')`; note 2 fails with
   `TypeError("'NoneType' object is not subscriptable")`. Expected: note 2 retries the load
   and reports the same real cause.

### Example Scenario

The weights download but `config.json` is cut short by an interrupted transfer. Note 1 fails
with the real error. Notes 2 through 40 each fail with a `NoneType` error. The summary lists
forty failures, thirty-nine of which name the wrong problem.

### Notes For A Fix

Load into locals and assign all three attributes only after every step succeeds:

```python
model, processor = load(self.model_name)
config = load_config(self.model_name)
self._model, self._processor, self._config = model, processor, config
```

That restores the guard's meaning (`self._model is not None` means "fully loaded") and lets
the next note retry the load.

Constraint: the MLX imports must stay inside the method. That is a named invariant in
[AGENTS.md](../AGENTS.md), guarded by a subprocess test, and it keeps `--no-transcribe` and the
default suite model-free. Pairs with [KI-09](#ki-09), which decides whether a load failure
should stop transcription for the rest of the batch.

---

<a id="ki-07"></a>

## KI-07 — Link-syntax characters in a note name break the Obsidian embed

**Severity:** Medium
**Likelihood:** Rare
**Path:** Unusual Input
**Area:** Code
**Where:** [writer.py](../src/supernote_export/writer.py) — `embed = f"![[{pdf_filename}]]`
**Source:** internal `/code-review high`, gpt-5.6-sol, gemini-3.1-pro-high — repo review, 2026-08-10

### What Happens

`build_markdown` drops the filename straight into the wiki-link:

```python
embed = f"![[{pdf_filename}]]\n"
```

Obsidian reads `[` and `]` as link syntax, the pipe character as an alias separator, `#` as a
heading link and `^` as a block reference. A name containing any of them produces an embed
that points somewhere else or does not render.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4 for the text; the Obsidian rendering is `predicted, not run`.

1. Call `build_markdown("x", "Status #2.pdf")`, which is what a note renamed `Status #2` on the
   device produces.
2. Observed: the last line is `![[Status #2.pdf]]`.
3. Open it in Obsidian. Predicted: an unresolved link to a heading `2.pdf` in a note called
   `Status`, and no PDF preview.

### Example Scenario

You rename a note on the device to `Status #2`. The output pair is `Status #2.pdf` and
`Status #2.md`, and the Markdown holds `![[Status #2.pdf]]`. Obsidian shows an unresolved
link. The PDF sits right beside it, unreachable from the note.

### Notes For A Fix

Obsidian's wiki-link syntax has no escape for these characters, so the fix cannot live in the
embed alone. Two options, and they are not equivalent:

- **Strip or replace the characters in `naming.py`.** The embed then always works, at the
  cost of output files no longer matching the name you chose on the device, which cuts against
  the reservation rule that exists to honor those names.
- **Emit a standard Markdown link, `[name](name.pdf)`**, which supports escaping. It always
  resolves, but Obsidian shows no inline PDF preview, so the note loses the "the original is
  one glance away" property the design rests on.

First check which of these characters the device allows in a note name; if it allows none,
this entry can close as unreachable. If naming changes, [KI-01](#ki-01) is in the same code and
the two should be planned together. [UNK-08](OPEN_QUESTIONS.md#unk-08) asks the related question
of how a bare name resolves when several folders hold the same one.

---

<a id="ki-08"></a>

## KI-08 — A page that really starts with a code fence is mangled

**Severity:** Medium
**Likelihood:** Rare
**Path:** Unusual Input
**Area:** Code
**Where:** [transcribe.py](../src/supernote_export/transcribe.py) — `def _strip_code_fence(`
**Source:** internal `/code-review high`, gpt-5.6-sol, gemini-3.1-pro-high — repo review, 2026-08-10
**Reconfirmed:** gemini-3.1-pro-high — repo review, 2026-09-01

### What Happens

`_strip_code_fence` assumes an opening fence came from the model wrapping its answer, not from
the page itself.

```python
stripped = text.strip()
if not stripped.startswith("```"):
    return stripped
lines = stripped.splitlines()[1:]  # drop the opening fence and any language tag
if lines and lines[-1].strip() == "```":
    lines = lines[:-1]  # drop the closing fence
return "\n".join(lines).strip()
```

The opening fence is removed unconditionally. The closing one is removed only if it is the
last line. When the page starts with a fenced snippet followed by more writing, the opener
goes and the closer stays.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Call `_strip_code_fence` on a page that starts with a fenced `bash` block holding `ls -la`,
   followed by the line `Notes underneath.`
2. Observed: `'ls -la\n```\nNotes underneath.'`. The opener is gone and the closer remains, so
   everything after it renders as code. Expected: the text unchanged.

### Example Scenario

You sketch a shell command at the top of a page, fence it, and write notes underneath. The
transcription loses the opening fence and keeps the closing one, so Obsidian renders the rest
of the page as a code block.

A second trigger reaches the same state from the other side: the model wraps its whole answer
in a fence *and* adds a remark after it. The closing fence is then not the last line, so it
stays, and the opener is stripped regardless.

### Notes For A Fix

A first improvement: strip only when the last line is also a fence **and** the total fence
count is even. That fixes the scenario above, since a fenced snippet followed by prose leaves
an odd count.

It is not a complete answer. A page that is *entirely* one fenced block has an even count and
a fence at each end, so the rule still unwraps it. Text alone cannot separate a wrapper the
model added from markup the page really had. So either accept that residue with the even-count
rule, which is strictly better than today, or make the wrapper detectable: ask for a delimiter
the prompt controls, and strip only that.

`tests/test_transcribe.py` covers the stripper. Add the "page starts with real fenced content"
and "whole page is one fenced block" cases as failing tests first. Cheap to fix with
[KI-11](#ki-11), which lives in the same two functions.

---

<a id="ki-14"></a>

## KI-14 — Outputs are written mode 0600, ignoring the user's umask

**Severity:** Medium
**Likelihood:** Rare
**Path:** Happy Path
**Area:** Code
**Where:** [writer.py](../src/supernote_export/writer.py) — `tempfile.mkstemp(`
**Source:** gpt-5.6-sol, gemini-3.1-pro-high, internal /code-review high — repo review, 2026-09-01

### What Happens

Staging goes through `tempfile.mkstemp`, which creates the file mode 0600 by design, because
it is a security primitive. `os.replace` keeps the source file's mode, so the published output
keeps 0600 rather than the mode a normal write would produce.

```python
fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
tmp = Path(tmp_name)
try:
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
```

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Set umask 022 and convert one note.
2. Write a plain file into the same output folder.
3. Observed: `2025-08-17.md` and `2025-08-17.pdf` are `-rw-------`; the plain file is
   `-rw-r--r--`. Expected: the outputs match the plain file.

### Example Scenario

A vault on a shared machine, or one served by a process that runs as a different user, gets
files nobody but the owner can read. The tool reports success; the failure shows up later, in
the other program. On a single-user Mac where Obsidian and the sync client run as you, nothing
breaks, which is why this is Rare.

### Notes For A Fix

Two ways, and the second is the one to prefer:

- `os.chmod(tmp, 0o666 & ~current_umask)` before the rename. Reading the umask means setting
  it and restoring it, which is not thread-safe.
- Create the temp file with `os.open(..., O_CREAT | O_EXCL | O_WRONLY, 0o666)` and a unique
  name built from `uuid4()`, so the mode goes through the umask as an ordinary write does.

Constraint: the name must stay unique per run, which stops two runs over one output folder
cleaning up each other's staging file, and the staged file must still be removed if the write
fails.

**Rating note:** both external reviewers rated this High. Filed at Medium because High is for
a silently wrong *result*, and the file content is correct; the harm needs a second user or
process, and `chmod` works around it.

---

<a id="ki-16"></a>

## KI-16 — A failing progress callback is recorded as a conversion failure

**Severity:** Medium
**Likelihood:** Rare
**Path:** External Interference
**Area:** Code
**Where:** [pipeline.py](../src/supernote_export/pipeline.py) — `on_progress(index, total, note_path, "convert")`
**Source:** internal /code-review high — repo review, 2026-09-01

### What Happens

`on_progress` is called inside the same `try` that guards conversion, and the handler catches
everything:

```python
if on_progress is not None:
    on_progress(index, total, note_path, "convert")

pdf_bytes = convert.note_to_pdf(note_path, vectorize=vectorize)
```

So an exception raised by the *reporting* path is blamed on the note. The callback runs before
conversion starts, so a callback that always raises fails every note and converts nothing.

The realistic trigger is a closed stderr. `cli._print_progress` prints to stderr, and
`supernote-export … 2>&1 | head` closes the pipe once `head` has its ten lines. The next print
raises `BrokenPipeError`.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Run one note with an `on_progress` callback that raises `BrokenPipeError(32, 'Broken pipe')`.
2. Observed: `converted 0`, and `Summary.failed` holds the note's own path with
   `BrokenPipeError(32, 'Broken pipe')`. Expected: the note converts, and the reporting error is
   handled apart from it.

### Example Scenario

You pipe a run through `head` to glance at the first few notes. From note eleven onward every
note is recorded as failed with `BrokenPipeError`, nothing more is converted, and the CLI exits
with code 1. The summary blames the notes.

### Notes For A Fix

Move the `on_progress` calls outside the `try`, or wrap them in their own narrow handler.
Reporting is not conversion, and its failure should not be recorded as one.

Decide separately what a broken pipe should do: for a CLI, exiting quietly is the convention,
and `cli.main` is the place for that. `pipeline.run` is importable, so letting a caller's
callback error propagate is defensible, as long as it is not filed under `Summary.failed`.

Constraint: "one bad note must not stop a batch" is a named invariant. Narrowing this `except`
must not narrow that.

---

<a id="ki-17"></a>

## KI-17 — The writer's atomicity test asserts the opposite of its name

**Severity:** Medium
**Likelihood:** Rare
**Path:** Happy Path
**Area:** Tests
**Where:** [test_writer.py](../tests/test_writer.py) — `def test_failure_while_publishing_leaves_the_previous_pair_intact(`
**Source:** gpt-5.6-sol, internal /code-review high — repo review, 2026-09-01

### What Happens

The test makes the `.md` rename fail, then checks that the old Markdown survived and that
exactly two files are present. It never checks the PDF's bytes, and the PDF has already been
replaced by then, because it is renamed first.

```python
assert (tmp_path / "2025-08-17.md").read_text(encoding="utf-8") == "first\n"
assert sorted(p.name for p in tmp_path.iterdir()) == ["2025-08-17.md", "2025-08-17.pdf"]
```

The pair is not intact: it is a new PDF beside an old Markdown, which is the mismatch
[UNK-04](OPEN_QUESTIONS.md#unk-04) describes. The test's name claims a property the code does
not have, and its assertions are too weak to notice.

A second, smaller problem: `monkeypatch.setattr(writer.os, "replace", …)` patches the `os`
module itself, since `writer.os` *is* `os`. `monkeypatch` undoes it afterwards, but the patch
is process-wide while it is in effect.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Write a pair with PDF `%PDF first` and Markdown `first\n`.
2. Write again with PDF `%PDF SECOND`, making the rename of the `.md` raise `OSError`.
3. Observed: the PDF holds `%PDF SECOND`, the Markdown holds `first\n`. The test passes.

### Example Scenario

Someone changes `write_note_outputs` to publish the Markdown first. That moves which half of
the pair survives a partial failure, and this test passes either way. The regression net has a
hole exactly where its name says it is strongest.

### Notes For A Fix

Rename the test for what it checks, and assert the whole state after the failure: which file
holds which bytes. If the intended guarantee really is "the previous pair survives", the code
has to change too, and that is [UNK-04](OPEN_QUESTIONS.md#unk-04)'s question.

For the patching: patch the function the writer calls, or inject the rename, so the test
scopes to the writer rather than to `os`.

Filed as a defect rather than a coverage gap because the test exists and misleads, which is
worse than its absence.

---

<a id="ki-18"></a>

## KI-18 — Discovery accepts folders and macOS `._` files as notes

**Severity:** Medium
**Likelihood:** Rare
**Path:** External Interference
**Area:** Code
**Where:** [discover.py](../src/supernote_export/discover.py) — `input_path.rglob(`
**Source:** gpt-5.6-sol — full-codebase review (folder member, filed as ENH-07); internal repo review, 2026-12-02 (`._` member)

### What Happens

`discover_notes` returns every path whose name ends in `.note`:

```python
notes = sorted(input_path.rglob(f"*{NOTE_SUFFIX}"))
return [(note, note.parent.relative_to(input_path)) for note in notes]
```

Two kinds of path match that are not notes:

- **A folder named `*.note`.** `rglob` matches directories as well as files, so a folder
  called `Archive.note` is handed to `supernotelib` and fails.
- **A macOS AppleDouble file, `._<name>.note`.** macOS writes these beside each file on
  volumes without native extended attributes (exFAT cards, some network shares, unpacked zip
  archives). Each one fails with `UnsupportedFileFormat`.

Each failure is recorded per note, so the batch continues, but the run exits 1 every time
until the stray path is removed. A script or scheduled run reads that as a failed export.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4 for the `._` member.

1. Put `20250817_120000.note` and a junk file `._20250817_120000.note` in the input folder.
2. Run with `--no-transcribe`.
3. Observed: `[1/2] Converting ._20250817_120000.note`, then
   `1 converted, 0 skipped, 1 failed`, `UnsupportedFileFormat('unsupported file format')`,
   exit code 1. Expected: the `._` file is ignored and the run exits 0.

### Example Scenario

You copy your notes off an exFAT SD card. Every note has a `._` twin. Every run reports as
many failures as there are notes, and the real failures are lost among them.

### Notes For A Fix

Filter on `is_file()`, and skip names that start with `._`. Consider skipping every
dot-prefixed name and hidden folder, which also covers sync clients' temp files; decide that
deliberately, since a note the user named `.something` would be skipped too.

Decide at the same time whether `.NOTE` should match. `NOTE_SUFFIX` is compared exactly in both
branches, so an uppercase extension is rejected even on a case-insensitive filesystem. The
device always writes lowercase, so staying strict is also defensible.

`tests/test_discover.py` covers discovery; add one failing test per member first.

**History:** the folder member was ENH-07 until 2026-12-02. It moved here, joined by the `._`
member, because a stray path makes every run exit 1, which is a wrong result rather than a
missing feature.

---

<a id="ki-10"></a>

## KI-10 — A bad `--input` prints a traceback

**Severity:** Low
**Likelihood:** Likely
**Path:** Unusual Input
**Area:** Code
**Where:** [cli.py](../src/supernote_export/cli.py) — `summary = run(`, [discover.py](../src/supernote_export/discover.py) — `raise FileNotFoundError(input_path)`
**Source:** internal `/code-review high`, gpt-5.6-sol, gemini-3.1-pro-high — repo review, 2026-08-10
**Reconfirmed:** gemini-3.1-pro-high — repo review, 2026-09-01

### What Happens

`discover_notes` raises `FileNotFoundError` or `ValueError` before the per-note error handling
in `pipeline.run` is reached, and `cli.main` wraps nothing:

```python
summary = run(
    args.input,
    args.output,
    transcriber=transcriber,
    pdf_mode=args.pdf_mode,
    max_pixels=args.max_pixels,
    overwrite=args.overwrite,
    on_progress=_print_progress,
)
_print_summary(summary)
return 1 if summary.failed else 0
```

The exception leaves `main` and Python prints a stack trace.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Run `python -m supernote_export --input /no/such/path --output out --no-transcribe`.
2. Observed: a traceback ending in `FileNotFoundError: /no/such/path`. Expected: one line on
   stderr and a non-zero exit code.

### Example Scenario

You mistype the input path. Instead of one line naming it, you get several frames of
traceback, with the useful line last.

### Notes For A Fix

Catch `FileNotFoundError` and `ValueError` around the `run` call in `cli.main`, print one line
to stderr, and return a non-zero exit code. Keep the catch narrow: a broad `except Exception`
would also hide bugs that should surface. The exit-code path has no test today, which is part
of [ENH-03](ENHANCEMENTS.md#enh-03).

**Rating note:** lowered from Medium to Low on 2026-12-02. The traceback's last line names the
missing path and the exit code is non-zero, so nothing is wrong except the presentation, which
is the Low definition.

---

<a id="ki-11"></a>

## KI-11 — Indentation on a page's first line is stripped

**Severity:** Low
**Likelihood:** Rare
**Path:** Unusual Input
**Area:** Code
**Where:** [transcribe.py](../src/supernote_export/transcribe.py) — `body = text.strip()`
**Source:** internal `/code-review high`, gpt-5.6-sol, gemini-3.1-pro-high — repo review, 2026-08-10

### What Happens

Two `strip()` calls on the way out remove leading whitespace from the first line of every
page. `assemble_transcription` does it per page:

```python
body = text.strip()
```

and `_strip_code_fence` does it again with `stripped = text.strip()`. The prompt asks the model
to preserve indentation, so this undoes work the model did correctly.

### Steps To Reproduce

Observed 2026-12-02 on 0.7.4.

1. Call `assemble_transcription(["    - continued sub-bullet"], "none")`.
2. Observed: `'- continued sub-bullet'`. Expected: the four leading spaces kept.

### Example Scenario

A page begins with a sub-bullet that continues a list from the previous page. The model
transcribes it with four leading spaces. Both `strip()` calls remove them, so Obsidian renders
a top-level bullet and the nesting is lost.

### Notes For A Fix

The calls exist to detect a blank page and to trim trailing newlines, neither of which needs
leading whitespace removed. Use `strip()` for the emptiness test but keep the original text:

```python
if not text.strip():
    continue
body = text.rstrip()
```

`_strip_code_fence` needs both of its paths fixed. Its early return hands back the stripped
value for every page without a fence, which is most of them. Test the fence on a stripped copy
and return the `rstrip()`-ed original. Fix with [KI-08](#ki-08), in the same two functions.
