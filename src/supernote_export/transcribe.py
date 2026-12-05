"""Transcribe handwriting locally with an MLX vision-language model.

The transcriber sits behind the ``Transcriber`` protocol, so the pipeline and its
tests depend only on ``transcribe_pages``. ``MlxVlmTranscriber`` is the MLX-VLM
implementation. Model weights go wherever Hugging Face caches them,
``~/.cache/huggingface`` by default. This module sets no environment variables of
its own — export ``HF_HOME`` to move them.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Protocol, runtime_checkable

from PIL import Image

DEFAULT_MODEL = "mlx-community/Qwen3-VL-30B-A3B-Instruct-8bit"
PAGE_SEPARATOR = "\n\n---\n\n"  # a horizontal rule between pages
PLAIN_SEPARATOR = "\n\n"  # just a blank line between pages
PAGE_MARKER_CHOICES = ("none", "line-break", "page-numbers")

PROMPT = (
    "You are transcribing one page of handwritten notes.\n"
    "Reproduce the page as GitHub-flavored Markdown, preserving its layout and "
    "structure: headings, bullet and numbered lists, checkboxes, indentation, "
    "tables, and columns.\n"
    "Transcribe the text exactly as written. Do not summarize, correct, "
    "translate, rephrase, or invent any content.\n"
    "For any word or mark you genuinely cannot read, write [?].\n"
    "If the page is blank, output nothing at all.\n"
    "Output only the transcription itself — no preamble, no commentary, and do "
    "not wrap it in a Markdown code fence."
)


def assemble_transcription(pages: list[str], page_markers: str) -> str:
    """Join per-page transcriptions into the note body.

    ``pages`` holds one entry per *source* page, in order, with blank pages as
    empty strings. So a page's 1-based index is its real page number. Blank pages
    are dropped, but their numbers are used up: under ``"page-numbers"``, the page
    after a blank one keeps its real number. That leaves a gap rather than a
    renumber, so the headings stay lined up with the embedded PDF.

    ``page_markers``:
      - ``"none"``          — a blank line between pages.
      - ``"line-break"``    — a ``---`` rule between pages.
      - ``"page-numbers"``  — a ``## Page N`` heading above each page.
    """
    blocks: list[str] = []
    for index, text in enumerate(pages):
        body = text.strip()
        if not body:
            continue  # blank page: dropped, but its number is still used up
        if page_markers == "page-numbers":
            blocks.append(f"## Page {index + 1}\n\n{body}")
        else:
            blocks.append(body)
    separator = PAGE_SEPARATOR if page_markers == "line-break" else PLAIN_SEPARATOR
    return separator.join(blocks)


def _strip_code_fence(text: str) -> str:
    """Remove an outer ``` or ```markdown fence the model may add despite the prompt."""
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.splitlines()[1:]  # drop the opening fence and any language tag
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]  # drop the closing fence
    return "\n".join(lines).strip()


class TranscriberLoadError(RuntimeError):
    """The model could not be loaded, so no note in the batch can be transcribed.

    ``pipeline.run`` stops the batch on this error, where any other error fails only
    the note it came from.
    """


@runtime_checkable
class Transcriber(Protocol):
    """Anything that can turn a note's page images into Markdown text."""

    def transcribe_pages(self, images: list[Image.Image]) -> str: ...


class MlxVlmTranscriber:
    """Transcribe pages with an MLX vision-language model, Qwen3-VL by default."""

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        max_tokens: int = 4096,
        page_markers: str = "none",
    ) -> None:
        self.model_name = model
        self.max_tokens = max_tokens
        self.page_markers = page_markers
        self._model = None
        self._processor = None
        self._config = None

    def _ensure_loaded(self) -> None:
        if self._model is None:
            from mlx_vlm import load
            from mlx_vlm.utils import load_config

            # Assign only once every step has succeeded, so a load that fails part-way
            # leaves _model as None and a later call retries it.
            try:
                model, processor = load(self.model_name)
                config = load_config(self.model_name)
            except Exception as error:
                raise TranscriberLoadError(
                    f"Could not load model {self.model_name}: {error!r}"
                ) from error
            self._model, self._processor, self._config = model, processor, config

    def _transcribe_one(self, image_path: str) -> str:
        from mlx_vlm import generate
        from mlx_vlm.prompt_utils import apply_chat_template

        formatted = apply_chat_template(self._processor, self._config, PROMPT, num_images=1)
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

    def transcribe_pages(self, images: list[Image.Image]) -> str:
        self._ensure_loaded()
        # One entry per source page, in order, with blank pages left as "", so that
        # assemble_transcription can key its page numbers to real page positions.
        transcriptions: list[str] = []
        # mlx-vlm reads images from paths, so each page goes to a scratch file.
        with tempfile.TemporaryDirectory() as tmp:
            for index, image in enumerate(images):
                page_path = Path(tmp) / f"page_{index}.png"
                image.convert("RGB").save(page_path)
                transcriptions.append(self._transcribe_one(str(page_path)))
        return assemble_transcription(transcriptions, self.page_markers)
