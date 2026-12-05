import importlib.util
from pathlib import Path

import pytest

from supernote_export import cli
from supernote_export.cli import _print_progress, build_parser, main
from supernote_export.pipeline import Summary


def _parse(*argv):
    return build_parser().parse_args(["--input", "in", "--output", "out", *argv])


def test_page_markers_defaults_to_none():
    assert _parse().page_markers == "none"


def test_page_markers_accepts_the_three_modes():
    for mode in ("none", "line-break", "page-numbers"):
        assert _parse("--page-markers", mode).page_markers == mode


def test_page_markers_rejects_unknown_mode():
    with pytest.raises(SystemExit):
        _parse("--page-markers", "heading")


def test_old_page_separators_flag_is_gone():
    with pytest.raises(SystemExit):
        _parse("--page-separators")


def test_print_progress_convert_line(capsys):
    _print_progress(1, 3, Path("/notes/a.note"), "convert")
    assert capsys.readouterr().err.strip() == "[1/3] Converting a.note"


def test_print_progress_skip_line(capsys):
    _print_progress(2, 3, Path("/notes/b.note"), "skip")
    assert capsys.readouterr().err.strip() == "[2/3] Skipping b.note (exists)"


# --- Start-up failures: caught before the batch, reported in one line (KI-09, KI-10) ---


def _no_mlx_vlm(monkeypatch):
    """Make ``mlx_vlm`` look uninstalled, whether or not this environment has it."""
    real_find_spec = importlib.util.find_spec

    def find_spec(name, *args, **kwargs):
        if name == "mlx_vlm":
            return None
        return real_find_spec(name, *args, **kwargs)

    monkeypatch.setattr(importlib.util, "find_spec", find_spec)


def _fail_if_run(*args, **kwargs):
    raise AssertionError("run() was called; the start-up check should have stopped first")


def test_missing_input_path_exits_2_with_one_line(tmp_path, capsys):
    missing = tmp_path / "no-such-folder"
    code = main(["--input", str(missing), "--output", str(tmp_path / "out"), "--no-transcribe"])
    err = capsys.readouterr().err
    assert code == 2
    assert str(missing) in err
    assert "Traceback" not in err


def test_input_that_is_not_a_note_exits_2(tmp_path, capsys):
    stray = tmp_path / "notes.txt"
    stray.write_text("not a note")
    code = main(["--input", str(stray), "--output", str(tmp_path / "out"), "--no-transcribe"])
    err = capsys.readouterr().err
    assert code == 2
    assert "Not a .note file" in err


def test_missing_transcribe_extra_exits_2_before_any_conversion(tmp_path, monkeypatch, capsys):
    _no_mlx_vlm(monkeypatch)
    monkeypatch.setattr(cli, "run", _fail_if_run)
    code = main(["--input", str(tmp_path), "--output", str(tmp_path / "out")])
    err = capsys.readouterr().err
    assert code == 2
    assert "[transcribe]" in err
    assert "--no-transcribe" in err


def test_no_transcribe_does_not_need_the_extra(tmp_path, monkeypatch):
    _no_mlx_vlm(monkeypatch)
    code = main(["--input", str(tmp_path), "--output", str(tmp_path / "out"), "--no-transcribe"])
    assert code == 0


def test_summary_reports_a_stopped_batch_once(capsys):
    summary = Summary(
        failed=[(Path("a.note"), "TranscriberLoadError('Could not load model x')")],
        not_attempted=[Path("b.note"), Path("c.note")],
        stopped=True,
    )
    cli._print_summary(summary)
    out = capsys.readouterr()
    assert "2 not attempted" in out.out
    assert out.err.count("Could not load model x") == 1
    assert "Stopped" in out.err
