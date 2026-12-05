# Enhancements

Candidate work, highest priority first. [ROADMAP.md](ROADMAP.md) carries the one-line index;
this file carries enough detail to pick an item up without digging.

Each entry has a stable ID. Use it in branch names (`feature/enh-01-<slug>`) and in the
CHANGELOG entry that closes it. How an entry enters, ships or is dropped is in
[ROADMAP.md](ROADMAP.md).

**IDs are assigned in ascending order and never reused**, including after an entry is
deleted. The next free ID is **ENH-15**. ENH-07 moved to [KI-18](KNOWN_ISSUES.md#ki-18) on
2026-12-02.

Entries are ordered by priority, then by ascending ID. Nothing here is scheduled.

## Priority

The `project-docs` roadmap check reads these levels from the template bundled with
`project-docs`. This table is for reading: editing it changes nothing.

Priority is about value, not urgency. Effort is a rough estimate: a session, or days.

| Level | Means |
| ----- | ----- |
| **High** | Closes a gap hit during real use. |
| **Medium** | Worth doing when the area is already open. Removes a sharp edge or a duplication. |
| **Low** | Tidying. Do it while passing through. |

---

<a id="enh-01"></a>

## ENH-01 — Load each notebook once instead of twice per note

**Priority:** Medium · **Effort:** ~2 hours
**Where:** [convert.py](../src/supernote_export/convert.py) — `def _load(` · **Regression Net:** `tests/test_convert.py`, `tests/test_pipeline.py`
**Source:** gpt-5.6-sol — full-codebase review
**Reconfirmed:** gpt-5.6-sol — repo review, 2026-09-01

### What It Is

`note_to_pdf` and `note_to_page_images` each call `_load` on the same file:

```python
def _load(note_path: Path | str) -> sn.Notebook:
    return sn.load_notebook(str(note_path))
```

So a note that gets both a PDF and a transcription is read from disk and parsed twice. Load it
once in `pipeline.run` and pass the `Notebook` to both, or add one `convert` helper that
returns the PDF bytes and the page images together.

### Why It Matters

The better reason is consistency, not speed. The two loads are separate reads of a file that a
sync client may be rewriting, so the archival PDF can come from one revision of the note and
the transcription from another, with nothing to show it happened. The window is about a second
and needs a sync to land inside it, so this is a sharp edge rather than an observed failure.

Speed is the smaller reason. The first read is what pulls a cloud-synced file down; the second
reads the local copy. So this doubles the parse and a local read, not the download. Measure
before assuming the saving is large. [KI-15](KNOWN_ISSUES.md#ki-15) is the same class of
staleness at a coarser grain.

### Notes For The Work

Changing `note_to_pdf` and `note_to_page_images` to accept a `Notebook` moves the loading
decision to the caller, which is where the batch context lives. Keep path-accepting wrappers if
the current signatures are worth keeping for library callers.

A combined helper pairs with [ENH-06](#enh-06): if the page images become an iterator, the
helper returns the PDF bytes plus that iterator from a single load.

Constraint: `tests/test_convert.py` calls both functions with a path against the committed
fixture, and `tests/test_pipeline.py` asserts the transcriber sees the fixture's three pages.

---

<a id="enh-02"></a>

## ENH-02 — Validate options at the library seam, not just in argparse

**Priority:** Medium · **Effort:** ~3 hours
**Where:** [pipeline.py](../src/supernote_export/pipeline.py) — `vectorize = pdf_mode == "vector"`, [convert.py](../src/supernote_export/convert.py) — `if max_pixels <= 0 or pixels <= max_pixels:` · **Regression Net:** `tests/test_pipeline.py`, `tests/test_convert.py`
**Source:** gpt-5.6-sol — full-codebase review
**Reconfirmed:** gpt-5.6-sol — repo review, 2026-09-01

### What It Is

`page_markers`, `pdf_mode` and `max_pixels` are checked only by argparse. Call `run()` or
`MlxVlmTranscriber()` directly with a bad value and it silently falls back to a default:

```python
vectorize = pdf_mode == "vector"
```

Anything that is not the string `"vector"` becomes raster. `assemble_transcription` treats any
unrecognized `page_markers` as `"none"`. Neither says a word. Validate in the functions
themselves and raise on an unknown value.

### Why It Matters

The package is installable and importable, so `run()` is a public entry point, not just
something the CLI calls. A caller's typo, `pdf_mode="verctor"`, produces raster PDFs that look
plausible and are not what was asked for.

### Notes For The Work

Decide at the same time what a non-positive `--max-pixels` means. `_downscale_to_max_pixels`
treats any value at or below zero as "no cap":

```python
if max_pixels <= 0 or pixels <= max_pixels:
    return image
```

That is an undocumented way to switch the cap off. The CLI help does not mention it, and with
the cap off a full page goes to the model at 4.9M pixels, past the resolution cliff
([UNK-02](OPEN_QUESTIONS.md#unk-02)). Either document it as the escape hatch it is, or restrict
it to `0` and reject negatives.

---

<a id="enh-03"></a>

## ENH-03 — Fill the test gaps: failure recovery, CLI exit codes, vector PDF

**Priority:** Medium · **Effort:** ~half a day
**Where:** [pipeline.py](../src/supernote_export/pipeline.py) — `except Exception as error:`, [cli.py](../src/supernote_export/cli.py) — `return 1 if summary.failed else 0`, [convert.py](../src/supernote_export/convert.py) — `def note_to_pdf(` · **Regression Net:** `tests/test_pipeline.py`, `tests/test_cli.py`, `tests/test_convert.py`
**Source:** internal `/code-review high` — repo review, 2026-08-10
**Reconfirmed:** gemini-3.1-pro-high — repo review, 2026-09-01

### What It Is

Three paths have no test:

- **Per-note failure recovery.** `pipeline.run` catches per note and appends to
  `Summary.failed`, which is a named invariant, and nothing exercises it.
- **`cli.main`'s exit code and summary output.** `_print_summary` and the
  `return 1 if summary.failed else 0` line are uncovered.
- **Vector `--pdf-mode`.** Raster is covered by the pipeline test's `%PDF-` check; the
  `vectorize=True` branch is not.

### Why It Matters

"One bad note must not stop a batch" is the invariant that makes the tool usable over a folder
of real notes, and only reading the code asserts it. A refactor that turned the `except` into
a re-raise would pass the whole suite.

### Notes For The Work

The failure path is easy to drive with a `Transcriber` that raises; the fake transcriber
pattern is already in `tests/test_pipeline.py`. `cli.main` takes an `argv` list, so it can be
called directly and its return value asserted, with `capsys` for the summary text.

Vector conversion is slower than raster on the fixture but still runs in a test; assert the
`%PDF-` header and that the bytes differ from the raster render.

Related: [KI-10](KNOWN_ISSUES.md#ki-10) adds an exit path that this coverage should include.

---

<a id="enh-04"></a>

## ENH-04 — Make the `vlm` eval's cache check honest

**Priority:** Medium · **Effort:** ~2 hours
**Where:** [test_vlm_eval.py](../tests/test_vlm_eval.py) — `def _require_cached_model(` · **Regression Net:** the eval itself, run with `pytest -m vlm`
**Source:** internal `/code-review high` — repo review, 2026-08-10

### What It Is

The eval skips itself when the model is not cached, so a checkout without the weights does not
try to download tens of gigabytes. The check looks only for `config.json`, which is the first
file Hugging Face fetches and by far the smallest.

A partly cached model therefore passes the gate, and `pytest -m vlm` starts a multi-gigabyte
download instead of skipping.

### Why It Matters

The skip is the eval's whole safety property. As written it protects the case where nothing
has been fetched, and not the case that actually happens: an interrupted first run.

### Notes For The Work

Check for the weight shards, not just the config: the `model*.safetensors` files named in
`model.safetensors.index.json`, verified present in the snapshot folder. `huggingface_hub` can
resolve a cached file without network access, which keeps the check cheap.

Constraint: the eval must keep skipping rather than failing when the model is absent. That is
the deliberate opposite of the fixture test, which fails loudly, because the model is huge and
optional while the fixture is cheap and always there.

---

<a id="enh-05"></a>

## ENH-05 — Optional YAML front matter for Dataview

**Priority:** Medium · **Effort:** ~half a day
**Where:** [writer.py](../src/supernote_export/writer.py) — `def build_markdown(` · **Regression Net:** `tests/test_writer.py`

### What It Is

A flag that puts YAML front matter at the top of each `.md`: source note path, capture date,
page count, and the model that produced the transcription.

### Why It Matters

Obsidian's Dataview reads front matter. With it, a vault can list every note captured in a
date range, or every note transcribed by a model you have since replaced, which is the
question you ask when you change `--model` and want to know what to run again.

### Notes For The Work

The page count is `len(images)`, so it is in hand at write time. The capture date is not.
`naming.derive_name` returns an output *name*, and for a note renamed on the device it returns
the stem unchanged, with no date in it. Decide where the date comes from: parse the
`YYYYMMDD_HHMMSS` filename and omit the field when the stem is not a timestamp, or read the
capture time from the notebook's own metadata through `supernotelib`, which covers renamed
notes too.

`build_markdown` is a pure function with unit tests; the front matter belongs there, behind a
parameter. The values have to reach it from `pipeline.run`, which means widening its
signature. Keep it off by default: a vault that does not use Dataview gains nothing from a
header on every note.

Decide this together with [UNK-07](OPEN_QUESTIONS.md#unk-07). If provenance is recorded in the
`.md`, front matter is one natural home for it, and then part of this header stops being
optional.

---

<a id="enh-06"></a>

## ENH-06 — Stream page images instead of building them all

**Priority:** Medium · **Effort:** ~3 hours
**Where:** [convert.py](../src/supernote_export/convert.py) — `def note_to_page_images(`, [transcribe.py](../src/supernote_export/transcribe.py) — `class Transcriber(Protocol):` · **Regression Net:** `tests/test_convert.py`, `tests/test_pipeline.py`
**Source:** gpt-5.6-sol — full-codebase review
**Reconfirmed:** gemini-3.1-pro-high — repo review, 2026-09-01

### What It Is

`note_to_page_images` renders every page before the model sees any of them:

```python
images: list[Image.Image] = []
for page_number in range(notebook.get_total_pages()):
    image = image_converter.convert(page_number)
    images.append(_downscale_to_max_pixels(image, max_pixels))
return images
```

The `Transcriber` protocol takes `list[Image.Image]`, which writes that choice into the design.
An iterator would let each page be rendered, transcribed, and released in turn.

### Why It Matters

A long notebook holds every page in memory at once. At the 1.5M-pixel cap that is about 6 MB
per page in RGB, so a 200-page notebook holds well over a gigabyte, on a machine already
holding a 30-billion-parameter model. The model reads one page at a time.

### Notes For The Work

Changing the protocol is the real work; `transcribe_pages(images)` is the seam the whole test
strategy rests on. An `Iterable[Image.Image]` still satisfies every current caller and keeps
the fake transcribers working, but code that calls `len(images)` has to change, and
`tests/test_pipeline.py` asserts on exactly that.

Pairs with [ENH-01](#enh-01): one notebook load feeding one lazy page iterator.

---

<a id="enh-11"></a>

## ENH-11 — Run the test suite and lint in CI

**Priority:** Medium · **Effort:** ~2 hours
**Where:** [dependabot.yml](../.github/dependabot.yml) — `package-ecosystem: "pip"`, [pyproject.toml](../pyproject.toml) — `addopts = "-m 'not vlm'"` · **Regression Net:** the workflow itself
**Source:** internal repo review, 2026-12-02

### What It Is

A GitHub Actions workflow that runs `pytest` and `ruff format --check . && ruff check .` on
every push and pull request. The default suite needs no model and no setup: it converts the
committed fixture and fakes the transcriber. So it runs on a stock Linux runner with the base
install plus `[dev]`.

### Why It Matters

Nothing runs the suite except a person, on a Mac, before hand-off. Three things make that gap
matter now:

- **Dependabot was added without a check to test its pull requests.** Each one would arrive
  with no signal, and merging it means trusting an untested dependency bump.
  [UNK-09](OPEN_QUESTIONS.md#unk-09) asks whether Dependabot does anything here at all.
- **The supported range is a claim, not a test.** `pyproject.toml` declares Python 3.10 and
  later. Nothing has ever run the suite on 3.10. On 2026-12-02 the suite passed on 3.13 and 3.14
  (Linux, base install), and nothing else is known.
- **The base install is meant to run anywhere.** A Linux runner is exactly the "PDF-only, any
  platform" case the README promises, and the one a Mac developer never exercises.

### Notes For The Work

Use a matrix over the lowest and highest supported Python (3.10 and 3.14 today). Install with
`uv pip install -e .[dev]`, not `[transcribe]`: MLX is Metal-only and would fail on the runner,
and the lazy MLX import is what lets the suite run without it. The `HF_HOME` subprocess probe
in `tests/test_transcribe.py` runs fine without MLX.

The `vlm` eval stays out of CI. It needs the model, which is tens of gigabytes and Apple
Silicon only.

A lockfile (`uv.lock`) is worth deciding at the same time. Dependencies are floors only
(`mlx-vlm>=0.1.12`), so two installs a month apart can differ widely; see
[UNK-03](OPEN_QUESTIONS.md#unk-03). Once a workflow exists, add the `github-actions` ecosystem
to Dependabot so the workflow's own actions stay current.

---

<a id="enh-12"></a>

## ENH-12 — Keep the version number in one place

**Priority:** Medium · **Effort:** ~30 minutes
**Where:** [package init file](../src/supernote_export/__init__.py) — `__version__ =`, [pyproject.toml](../pyproject.toml) — `name = "supernote-export"` · **Regression Net:** a test that `supernote_export.__version__` equals the installed distribution's version
**Source:** internal repo review, 2026-12-02

### What It Is

The version is written twice: `version = "…"` in `pyproject.toml` and `__version__ = "…"` in
`src/supernote_export/__init__.py`. Every release edits both by hand.

### Why It Matters

The two have already drifted once. Release 0.7.2 bumped `pyproject.toml` alone, and
`__version__` read `0.1.0` until 0.7.3 fixed it (see the CHANGELOG). It is a duplication that
has caused a real defect, which is the Medium definition.

### Notes For The Work

Two standard ways:

- **Let hatchling read the version from the module.** Mark `version` as dynamic in `[project]`
  and point `[tool.hatch.version]` at `src/supernote_export/__init__.py`. One literal remains,
  in the package.
- **Read the installed version at run time.** `__version__ = importlib.metadata.version(
  "supernote-export")`, with `pyproject.toml` as the one literal. The editable install the
  project already requires makes this work in development too.

Either way, add a test that the two agree, so a third copy cannot creep back in.

---

<a id="enh-13"></a>

## ENH-13 — Transcribe through other model providers, local and cloud

**Priority:** Medium · **Effort:** ~2 days
**Where:** [transcribe.py](../src/supernote_export/transcribe.py) — `class Transcriber(Protocol):`, [cli.py](../src/supernote_export/cli.py) — `help=f"MLX-VLM model used for transcription` · **Regression Net:** `tests/test_pipeline.py`, plus new tests faked at the HTTP boundary
**Source:** owner request, 2026-12-04

### What It Is

Today the only transcriber is `MlxVlmTranscriber`, which loads a model in-process through
`mlx-vlm`. Add a provider choice, so the same pipeline can send pages to:

- **Local servers:** Rapid-MLX, llama.cpp's server and Ollama. All three expose an
  OpenAI-compatible `/v1/chat/completions` endpoint that takes images.
- **Cloud APIs:** the OpenAI API, which uses the same request shape, and the Anthropic API,
  which needs its own client.

So two new transcribers cover all five: one for OpenAI-compatible endpoints, with a base URL,
and one for Anthropic. The in-process MLX path stays the default.

### Why It Matters

- **One local model instead of two.** The owner's Rapid-MLX chat model,
  `lmstudio-community/Qwen3.8-27B-MLX-6bit`, is a native vision-language model: its
  checkpoint carries the vision tower. Pointing this tool at the running server would drop the
  separate 33.5 GB `Qwen3-VL-30B-A3B` download, and avoid two 20–35 GB models fighting for
  memory.
- **No Apple Silicon needed.** A remote or cloud provider makes transcription work on any
  machine, which today only PDF conversion does.
- **Model choice becomes a setting, not a code change.** [ENH-08](#enh-08)'s comparison harness
  gets much simpler once every candidate sits behind the same interface.

### Notes For The Work

- **The seam already exists.** The pipeline depends only on the `Transcriber` protocol and
  `assemble_transcription`, so a new provider is a new class plus CLI wiring. Keep the
  `## Page N` gap rule and `_strip_code_fence` shared by every provider.
- **Tests fake the HTTP boundary**, not the client internals, so the real request-building code
  runs. These layers are deterministic under a fake; only the live model is not.
- **Cloud means the handwriting leaves the Mac.** The README promises "entirely offline". A
  cloud provider must be an explicit opt-in, never a fallback, and the README must say what is
  sent. API keys come from the environment only, never a flag.
- **Thinking models.** Qwen3.8 thinks by default. Its reasoning would eat the per-page token cap
  ([KI-04](KNOWN_ISSUES.md#ki-04)) and could leak into the Markdown. Turn thinking off per
  request (`enable_thinking: false` in `chat_template_kwargs` for Qwen servers), or strip it.
- **The pixel cap is per model.** The 1.5M default was measured on Qwen3-VL only
  ([UNK-02](OPEN_QUESTIONS.md#unk-02)). Cloud APIs also resize or reject large images on their
  own terms. Keep the pre-render downscale in `convert.py` for every provider.
- **Lazy imports carry over.** An HTTP client must not become a base dependency for PDF-only
  users: put each provider behind its own extra, as `[transcribe]` does for MLX.
- **Whether Qwen3.8 is good enough to be the one model** is [ENH-14](#enh-14), which can run
  before this work.

---

<a id="enh-14"></a>

## ENH-14 — Compare Qwen3.8-27B with Qwen3-VL-30B-A3B on real handwriting

**Priority:** Medium · **Effort:** ~half a day
**Where:** [transcribe.py](../src/supernote_export/transcribe.py) — `DEFAULT_MODEL = "` · **Regression Net:** `tests/test_vlm_eval.py`
**Source:** owner request, 2026-12-04

### What It Is

Run both models over the same handwritten pages and compare the transcriptions:

- **Current default:** `mlx-community/Qwen3-VL-30B-A3B-Instruct-8bit`, a mixture-of-experts
  model with about 3B parameters active per token, 33.5 GB on disk.
- **Candidate:** `lmstudio-community/Qwen3.8-27B-MLX-6bit`, the owner's Rapid-MLX chat model.
  It is dense, 22.8 GB on disk, and its checkpoint carries a vision tower (`qwen3_5`
  architecture).

Record per model: accuracy read against the page, `[?]` count, empty or truncated pages,
seconds per page, and peak memory.

### Why It Matters

If Qwen3.8 transcribes as well, it can replace the default. That frees 33.5 GB of disk and
means one model for chat and transcription, not two competing for memory.

Published benchmarks favor Qwen3.8 where the two overlap: RealWorldQA 85.9 against 73.7,
CharXiv reasoning 83.7 against 48.9, MathVision 90.0 against 60.2. But the Qwen3.8 numbers are
probably in thinking mode, and no benchmark covers handwriting, which is all this tool reads.
Speed likely goes the other way, since a dense 27B model uses all its weights on every token.

### Notes For The Work

- **The mlx-vlm path may already run it.** The installed `mlx-vlm` 0.6.10 has a `qwen3_5`
  model module, so try `--model lmstudio-community/Qwen3.8-27B-MLX-6bit` with no code change
  first.
- **Thinking mode is the likely snag.** Qwen3.8 thinks by default. Reasoning text could fill the
  4096-token cap per page ([KI-04](KNOWN_ISSUES.md#ki-04)) or land in the Markdown. Check the
  raw output, and if it thinks, pass `enable_thinking=False` through the chat template.
- **Re-check the pixel cap.** The 1.5M default protects Qwen3-VL from an empty-output cliff
  ([UNK-02](OPEN_QUESTIONS.md#unk-02)). Qwen3.8's cliff is unknown, so sweep a few caps.
- **Use real pages, not only the fixture.** The committed fixture is the smoke test. Real pages
  are personal, so they stay in a local folder and out of the repo, as for
  [ENH-08](#enh-08), which is the general harness this one-off comparison could seed.
- **Run one model at a time.** Stop any Rapid-MLX server first: both models need 20–35 GB.
- **If Qwen3.8 wins,** changing `DEFAULT_MODEL` is its own bounded change: README's options
  table, the `vlm` eval's anchors and AGENTS.md's pixel-cap gotcha all name the current model.

---

<a id="enh-08"></a>

## ENH-08 — Model comparison harness over real pages

**Priority:** Low · **Effort:** ~1 day
**Where:** [test_vlm_eval.py](../tests/test_vlm_eval.py) — `EXPECTED_ANCHORS = [`

### What It Is

A script that runs the shortlisted models over the same few pages and writes their output side
by side, so changing the default is a measurement rather than a guess. The current shortlist is
the default `Qwen3-VL-30B-A3B-Instruct-8bit` plus the two documented alternatives,
`olmOCR-7B-0725-8bit` and `Qwen2.5-VL-7B-Instruct-8bit`.

### Why It Matters

The default was chosen by running it and reading the result. That was enough to ship, but there
is no record of how the alternatives compare on the handwriting this tool actually sees, and no
way to tell whether a newer model is better without repeating the informal process.

### Notes For The Work

This needs real pages, and real pages are personal, so the harness cannot ship with a corpus.
Point it at a local folder the user supplies, and keep the committed fixture as the smoke test.
The eval's anchor list is the closest existing machinery.

It also needs each model's safe pixel cap, which cannot be read from metadata; see
[UNK-02](OPEN_QUESTIONS.md#unk-02). A sweep per model is part of the comparison, not a
precondition for it.

---

<a id="enh-09"></a>

## ENH-09 — Drop the `Operating System :: MacOS` classifier

**Priority:** Low · **Effort:** ~15 minutes
**Where:** [pyproject.toml](../pyproject.toml) — `"Operating System :: MacOS",`
**Source:** gpt-5.6-sol — full-codebase review

### What It Is

The package declares itself macOS-only:

```toml
classifiers = [
    "Environment :: Console",
    "Operating System :: MacOS",
    "Programming Language :: Python :: 3",
    "Topic :: Text Processing :: Markup :: Markdown",
]
```

The base install is PDF-only conversion and runs anywhere. Only transcription needs macOS, and
that is already gated behind the `[transcribe]` extra and the lazy MLX import.

### Why It Matters

The classifier is what a package index shows and what tooling filters on. It tells a Linux user
the tool will not work for them, which is wrong for everything except the optional extra.

### Notes For The Work

Replace it with `"Operating System :: OS Independent"`. The macOS requirement belongs in the
README's Requirements section, where it already is. [ENH-11](#enh-11) would then prove the
claim on every push.

---

<a id="enh-10"></a>

## ENH-10 — Share the fixture constants through a test conftest

**Priority:** Low · **Effort:** ~1 hour
**Where:** [test_pipeline.py](../tests/test_pipeline.py) — `SAMPLE_NOTE = Path(` · **Regression Net:** the whole default suite
**Source:** internal `/code-review high` — repo review, 2026-08-10
**Reconfirmed:** gemini-3.1-pro-high — repo review, 2026-09-01

### What It Is

`SAMPLE_NOTE` is defined in three test modules (`test_pipeline.py`, `test_convert.py`,
`test_vlm_eval.py`), `SAMPLE_STEM` and `SAMPLE_PAGES` in two each. A `conftest.py` in `tests/`
would hold one copy.

### Why It Matters

Swapping the fixture means finding and editing every copy. [AGENTS.md](../AGENTS.md) lists the
three files so nobody misses one, which is a workaround for the duplication, not a fix.

### Notes For The Work

Move all three to a new `conftest.py` in `tests/`, as module constants or fixtures, and update
the testing section of [AGENTS.md](../AGENTS.md) to name the one place. Keep the values
unchanged so the assertions stay pinned to the committed fixture's real properties.
