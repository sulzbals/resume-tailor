"""Turn an assembled document into LaTeX: escaping, date formats and layout only."""

import re
from dataclasses import dataclass
from importlib.resources import files
from typing import Any
from urllib.parse import quote

import jinja2

from resume_tailor.domain.base import StrictModel
from resume_tailor.domain.config import SectionName
from resume_tailor.domain.document import ResumeDocument
from resume_tailor.domain.run import ErrorCode, ResumeTailorError
from resume_tailor.yaml_io import parse_yaml

STAGE = "latex generation"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

_ESCAPES = {
    "\\": r"\textbackslash{}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    **{character: "\\" + character for character in "&%$#_{}"},
}
_SPECIAL = re.compile("[" + re.escape("".join(_ESCAPES)) + "]")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


class TemplateManifest(StrictModel):
    id: str
    version: str
    sections: list[SectionName]
    max_pages: int


@dataclass
class Template:
    manifest: TemplateManifest
    source: str


class _Latex(str):
    """Text that is already LaTeX and must not be escaped again."""


def load_template(name: str) -> Template:
    folder = files("resume_tailor.rendering") / "templates"
    available = sorted(entry.name for entry in folder.iterdir() if entry.is_dir())
    if name not in available:
        raise ResumeTailorError(
            ErrorCode.INVALID_CONFIG,
            "setup",
            f"rendering.template '{name}' does not exist. Available: {', '.join(available)}",
        )
    manifest = parse_yaml((folder / name / "manifest.yaml").read_bytes())
    return Template(
        TemplateManifest.model_validate(manifest),
        (folder / name / "resume.tex.j2").read_text("utf-8"),
    )


def escape(text: str) -> str:
    """Escape LaTeX syntax. Line breaks and repeated spaces become one space."""
    text = re.sub(r"[ \t\r\n]+", " ", text).strip()
    if control := _CONTROL.search(text):
        raise ValueError(f"the text contains control character U+{ord(control[0]):04X}")
    return _SPECIAL.sub(lambda match: _ESCAPES[match[0]], text)


def format_month(value: str) -> str:
    year, month = value.split("-")
    return f"{MONTHS[int(month) - 1]} {year}"


def format_period(record: Any) -> str:
    """'Mar 2021 – Present', 'Jul 2018', or nothing for an undated record."""
    end = format_month(record.end_date) if record.end_date else None
    if record.start_date:
        return f"{format_month(record.start_date)} – {end or 'Present'}"
    return end or ""


def link(text: str, prefix: str = "") -> _Latex:
    """A link whose visible text is exactly the recorded value."""
    url = text.strip()
    if "://" not in url:
        url = (prefix or "https://") + url
    # Encode what a link cannot contain. '%' stays, as it marks existing encoding; hyperref
    # accepts '_' and '~' as they are.
    url = quote(url, safe=":/?#[]@!'()*+,;=%&")
    url = re.sub(r"[%#&]", lambda match: "\\" + match[0], url)
    return _Latex(rf"\href{{{url}}}{{{escape(text)}}}")


def render_latex(document: ResumeDocument, template: Template) -> str:
    environment = jinja2.Environment(
        block_start_string=r"\BLOCK{",
        block_end_string="}",
        variable_start_string=r"\VAR{",
        variable_end_string="}",
        comment_start_string=r"\#{",
        comment_end_string="}",
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        autoescape=False,  # HTML escaping; LaTeX escaping is done by finalize
        undefined=jinja2.StrictUndefined,
        finalize=lambda value: value if isinstance(value, _Latex) else escape(str(value)),
    )
    environment.filters |= {"link": link, "period": format_period}
    try:
        return environment.from_string(template.source).render(document=document)
    except (jinja2.TemplateError, ValueError) as error:
        raise ResumeTailorError(
            ErrorCode.RENDER_FAILED, STAGE, f"The LaTeX file could not be produced: {error}"
        ) from error
