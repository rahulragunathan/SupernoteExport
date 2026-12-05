import os
import subprocess
import sys
import types

import pytest

from supernote_export.transcribe import (
    MlxVlmTranscriber,
    TranscriberLoadError,
    _strip_code_fence,
    assemble_transcription,
)


def test_importing_transcribe_leaves_hf_home_unset():
    """Weights land wherever Hugging Face puts them; we impose no location.

    Runs in a subprocess with ``HF_HOME`` stripped, because the import-time
    environment can only be observed on a fresh interpreter.
    """
    env = {key: value for key, value in os.environ.items() if key != "HF_HOME"}
    probe = "import supernote_export.transcribe, os; print('HF_HOME' in os.environ)"
    result = subprocess.run(
        [sys.executable, "-c", probe],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "False"


def test_strips_markdown_language_fence():
    text = "```markdown\n# Heading\n\n- a\n```"
    assert _strip_code_fence(text) == "# Heading\n\n- a"


def test_strips_bare_fence():
    assert _strip_code_fence("```\nhello\n```") == "hello"


def test_leaves_unfenced_text_untouched():
    assert _strip_code_fence("# Heading\n\n- a") == "# Heading\n\n- a"


def test_handles_opening_fence_without_closing():
    assert _strip_code_fence("```markdown\n# Heading") == "# Heading"


def test_blank_stays_blank():
    assert _strip_code_fence("   \n  ") == ""


def test_assemble_none_joins_pages_with_a_blank_line():
    assert assemble_transcription(["one", "two"], "none") == "one\n\ntwo"


def test_assemble_line_break_joins_pages_with_a_rule():
    assert assemble_transcription(["one", "two"], "line-break") == "one\n\n---\n\ntwo"


def test_assemble_page_numbers_uses_true_source_page_numbers():
    # Page 2 is blank: it is dropped but page 3 keeps its real number (gap, no renumber).
    result = assemble_transcription(["one", "", "three"], "page-numbers")
    assert result == "## Page 1\n\none\n\n## Page 3\n\nthree"


def test_assemble_drops_blank_pages_without_leaving_gaps():
    assert assemble_transcription(["", "two", "   ", "four"], "none") == "two\n\nfour"


def test_assemble_empty_when_all_pages_blank():
    assert assemble_transcription(["", "  ", "\n"], "page-numbers") == ""


def test_a_failed_load_is_retried_by_the_next_call(monkeypatch):
    """KI-06: a load that fails part-way must not leave the transcriber half-loaded.

    Stub ``mlx_vlm`` modules stand in for the real package, so this runs without MLX.
    ``load`` succeeds and ``load_config`` fails once, which is the half-loaded case.
    """
    calls = {"load": 0, "load_config": 0}

    def load(name):
        calls["load"] += 1
        return "model", "processor"

    def load_config(name):
        calls["load_config"] += 1
        if calls["load_config"] == 1:
            raise ValueError("truncated config.json")
        return {"model_type": "stub"}

    mlx_vlm = types.ModuleType("mlx_vlm")
    mlx_vlm.load = load
    utils = types.ModuleType("mlx_vlm.utils")
    utils.load_config = load_config
    mlx_vlm.utils = utils
    monkeypatch.setitem(sys.modules, "mlx_vlm", mlx_vlm)
    monkeypatch.setitem(sys.modules, "mlx_vlm.utils", utils)

    transcriber = MlxVlmTranscriber(model="stub")
    with pytest.raises(TranscriberLoadError, match="truncated"):
        transcriber._ensure_loaded()
    transcriber._ensure_loaded()

    assert calls["load"] == 2
    assert transcriber._config == {"model_type": "stub"}


def test_a_load_failure_is_raised_as_transcriber_load_error(monkeypatch):
    """KI-09: the pipeline stops the batch only on this type, so the raw error must be wrapped."""
    cause = OSError("Repository not found")

    def load(name):
        raise cause

    mlx_vlm = types.ModuleType("mlx_vlm")
    mlx_vlm.load = load
    utils = types.ModuleType("mlx_vlm.utils")
    utils.load_config = lambda name: {}
    mlx_vlm.utils = utils
    monkeypatch.setitem(sys.modules, "mlx_vlm", mlx_vlm)
    monkeypatch.setitem(sys.modules, "mlx_vlm.utils", utils)

    with pytest.raises(TranscriberLoadError, match="no-such/model") as raised:
        MlxVlmTranscriber(model="no-such/model")._ensure_loaded()
    assert raised.value.__cause__ is cause
