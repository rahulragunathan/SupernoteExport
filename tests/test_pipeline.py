"""Integration tests for the pipeline: a real ``.note``, a fake transcriber.

These convert a committed sample note (``tests/fixtures/``) through real
``supernotelib``, faking only the ``Transcriber``. So the conversion boundary is
exercised without a multi-gigabyte model, and the suite runs anywhere with no setup.

The fixture keeps its on-device timestamp name (``20260717_012708.note``) on
purpose: it also exercises ``naming.py``'s ``YYYYMMDD_HHMMSS`` to ``YYYY-MM-DD``
conversion. The assertions below use the fixture's own properties, a ``2026-07-17``
output stem and three pages, so they are stable facts about a file the repo owns.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from supernote_export.pipeline import run
from supernote_export.transcribe import TranscriberLoadError

SAMPLE_NOTE = Path(__file__).parent / "fixtures" / "20260717_012708.note"
SAMPLE_STEM = "2026-07-17"
SAMPLE_PAGES = 3


class FakeTranscriber:
    """Records the pages it was handed and returns deterministic Markdown."""

    def __init__(self) -> None:
        self.calls: list[int] = []

    def transcribe_pages(self, images: list[Image.Image]) -> str:
        self.calls.append(len(images))
        return "# Fake transcription\n\n- point one"


def test_single_file_produces_pdf_and_md_side_by_side(tmp_path):
    fake = FakeTranscriber()
    summary = run(SAMPLE_NOTE, tmp_path, transcriber=fake)

    assert len(summary.converted) == 1
    assert not summary.failed

    pdf = tmp_path / f"{SAMPLE_STEM}.pdf"
    md = tmp_path / f"{SAMPLE_STEM}.md"
    assert pdf.exists() and md.exists()
    assert pdf.read_bytes()[:5] == b"%PDF-"  # real PDF from supernotelib

    text = md.read_text(encoding="utf-8")
    assert text.startswith("# Fake transcription")
    assert text.endswith(f"![[{SAMPLE_STEM}.pdf]]\n")

    # Transcriber saw the real page images.
    assert fake.calls == [SAMPLE_PAGES]


def test_rerun_skips_existing_unless_overwrite(tmp_path):
    fake = FakeTranscriber()
    run(SAMPLE_NOTE, tmp_path, transcriber=fake)

    second = run(SAMPLE_NOTE, tmp_path, transcriber=fake)
    assert len(second.skipped) == 1
    assert not second.converted

    third = run(SAMPLE_NOTE, tmp_path, transcriber=fake, overwrite=True)
    assert len(third.converted) == 1


def test_on_progress_reports_convert_then_skip_per_note(tmp_path):
    events: list[tuple[int, int, str, str]] = []

    def record(current, total, note_path, status):
        events.append((current, total, note_path.name, status))

    run(SAMPLE_NOTE, tmp_path, transcriber=FakeTranscriber(), on_progress=record)
    assert events == [(1, 1, SAMPLE_NOTE.name, "convert")]

    events.clear()
    run(SAMPLE_NOTE, tmp_path, transcriber=FakeTranscriber(), on_progress=record)
    assert events == [(1, 1, SAMPLE_NOTE.name, "skip")]


def test_no_transcriber_yields_embed_only_markdown(tmp_path):
    summary = run(SAMPLE_NOTE, tmp_path, transcriber=None)
    assert len(summary.converted) == 1
    md = (tmp_path / f"{SAMPLE_STEM}.md").read_text(encoding="utf-8")
    assert md == f"![[{SAMPLE_STEM}.pdf]]\n"


def test_missing_pdf_forces_reconversion_without_overwrite(tmp_path):
    run(SAMPLE_NOTE, tmp_path, transcriber=FakeTranscriber())
    (tmp_path / f"{SAMPLE_STEM}.pdf").unlink()

    fake = FakeTranscriber()
    second = run(SAMPLE_NOTE, tmp_path, transcriber=fake)

    assert not second.skipped, "a half-written pair must not count as done"
    assert len(second.converted) == 1
    assert (tmp_path / f"{SAMPLE_STEM}.pdf").exists()
    assert fake.calls == [SAMPLE_PAGES]


def test_missing_markdown_forces_reconversion_without_overwrite(tmp_path):
    run(SAMPLE_NOTE, tmp_path, transcriber=FakeTranscriber())
    (tmp_path / f"{SAMPLE_STEM}.md").unlink()

    second = run(SAMPLE_NOTE, tmp_path, transcriber=FakeTranscriber())

    assert not second.skipped
    assert (tmp_path / f"{SAMPLE_STEM}.md").exists()


# --- A model that cannot load stops the batch; an ordinary note failure does not (KI-09) ---


class RaisingTranscriber:
    """Raises the given error on every call and counts the calls."""

    def __init__(self, error: Exception) -> None:
        self.error = error
        self.calls = 0

    def transcribe_pages(self, images: list[Image.Image]) -> str:
        self.calls += 1
        raise self.error


def _three_notes(tmp_path: Path) -> Path:
    """Three copies of the fixture in their own folders, so each is a separate note."""
    root = tmp_path / "in"
    for folder in ("a", "b", "c"):
        (root / folder).mkdir(parents=True)
        (root / folder / SAMPLE_NOTE.name).write_bytes(SAMPLE_NOTE.read_bytes())
    return root


def test_a_load_failure_stops_the_batch_after_the_first_note(tmp_path):
    fake = RaisingTranscriber(TranscriberLoadError("Could not load model x"))
    summary = run(_three_notes(tmp_path), tmp_path / "out", transcriber=fake)

    assert fake.calls == 1
    assert len(summary.failed) == 1
    assert len(summary.not_attempted) == 2
    assert summary.stopped is True
    assert not list((tmp_path / "out").rglob("*.*"))


def test_an_ordinary_note_failure_does_not_stop_the_batch(tmp_path):
    fake = RaisingTranscriber(RuntimeError("bad page"))
    summary = run(_three_notes(tmp_path), tmp_path / "out", transcriber=fake)

    assert fake.calls == 3
    assert len(summary.failed) == 3
    assert summary.not_attempted == []
    assert summary.stopped is False
