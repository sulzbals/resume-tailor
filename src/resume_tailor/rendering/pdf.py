"""Compile LaTeX with Tectonic and check the result."""

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from resume_tailor.domain.run import ErrorCode, ResumeTailorError

STAGE = "pdf compilation"
TIMEOUT_SECONDS = 60


def _failed(message: str) -> ResumeTailorError:
    return ResumeTailorError(ErrorCode.COMPILATION_FAILED, STAGE, message)


def compile_pdf(tex_path: Path, timeout: int = TIMEOUT_SECONDS) -> int:
    """Write the PDF and compile.log beside the LaTeX file, and return the page count."""
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        output, problem = _run_tectonic(tex_path, work, timeout)
        tex_log = work / f"{tex_path.stem}.log"
        # TeX breaks long log lines at a byte count, which can split a character.
        details = tex_log.read_text("utf-8", errors="replace") if tex_log.exists() else ""
        tex_path.with_name("compile.log").write_text(f"{output}\n{details}", "utf-8")
        if problem:
            raise _failed(problem)

        # Tectonic succeeds even when a character is silently left out of the PDF.
        missing = sorted(set(re.findall(r"Missing character: There is no (\S+)", details)))
        if missing:
            raise _failed(f"The font has no glyph for: {' '.join(missing)}")

        pdf = work / f"{tex_path.stem}.pdf"
        try:
            pages = len(PdfReader(pdf).pages)
        except (OSError, PyPdfError) as error:
            raise _failed("Tectonic did not produce a readable PDF") from error
        shutil.move(pdf, tex_path.with_suffix(".pdf"))
        return pages


def _run_tectonic(tex_path: Path, work: Path, timeout: int) -> tuple[str, str | None]:
    """Return the program's output and a description of the problem, if any."""
    command = ["tectonic", "--untrusted", "--keep-logs", "--outdir", str(work), str(tex_path)]
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError:
        return "", "Tectonic is not installed. See https://tectonic-typesetting.github.io"
    except subprocess.TimeoutExpired:
        unit = "second" if timeout == 1 else "seconds"
        return "", f"Tectonic did not finish within {timeout} {unit}"
    if result.returncode:
        errors = [line for line in result.stdout.splitlines() if line.startswith("error:")]
        return result.stdout, "Tectonic failed. " + (errors[0] if errors else "See compile.log")
    return result.stdout, None


def check_page_limit(pages: int, max_pages: int) -> None:
    if pages > max_pages:
        raise ResumeTailorError(
            ErrorCode.LAYOUT_CONSTRAINT_VIOLATION,
            STAGE,
            f"The resume has {pages} pages, but the limit is {max_pages}. "
            "Nothing was removed; shorten the content or raise rendering.max_pages",
        )
