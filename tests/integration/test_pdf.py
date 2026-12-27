import shutil

import pytest
from pypdf import PdfReader

from resume_tailor.rendering.latex import render_latex
from resume_tailor.rendering.pdf import check_page_limit, compile_pdf

pytestmark = pytest.mark.tectonic


@pytest.fixture
def compile(tmp_path):
    def run(source: str, **options):
        tex = tmp_path / "resume.tex"
        tex.write_text(source, "utf-8")
        return compile_pdf(tex, **options)

    return run


def simple(body: str) -> str:
    return "\\documentclass{article}\\begin{document}" + body + "\\end{document}"


def test_counts_pages_and_keeps_the_log(compile, tmp_path):
    assert compile(simple("One\\newpage Two")) == 2
    assert len(PdfReader(tmp_path / "resume.pdf").pages) == 2
    assert (tmp_path / "compile.log").stat().st_size > 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["compile.log", "resume.pdf", "resume.tex"]


def test_page_limit(fails_with):
    check_page_limit(1, 1)
    with fails_with("LAYOUT_CONSTRAINT_VIOLATION"):
        check_page_limit(2, 1)


def test_invalid_latex(compile, tmp_path, fails_with):
    with fails_with("COMPILATION_FAILED"):
        compile(simple("\\undefinedcommand"))
    assert "undefinedcommand" in (tmp_path / "compile.log").read_text("utf-8")
    assert not (tmp_path / "resume.pdf").exists()


def test_character_missing_from_the_font(
    compile, make_document, template, content_data, tmp_path, fails_with
):
    content_data["summary"]["text"] = "Rocket 🚀 engineer"
    with fails_with("COMPILATION_FAILED") as caught:
        compile(render_latex(make_document(content_data), template))
    assert "🚀" in caught.value.error.message
    assert not (tmp_path / "resume.pdf").exists()


def test_timeout(compile, fails_with):
    with fails_with("COMPILATION_FAILED") as caught:
        compile(simple("\\loop\\iftrue\\repeat"), timeout=1)
    assert "1 second" in caught.value.error.message


def test_tectonic_not_installed(compile, monkeypatch, fails_with):
    monkeypatch.setenv("PATH", "")
    assert shutil.which("tectonic") is None
    with fails_with("COMPILATION_FAILED") as caught:
        compile(simple("x"))
    assert "not installed" in caught.value.error.message


def test_special_characters_and_links_survive(
    compile, make_document, template, tmp_path, content_data
):
    special = (
        "Quotes \"double\" 'single' `tick` -- dashes --- <tags> C# 50% $5 a_b ~x ^y {z} \\n | «ß»"
    )
    content_data["summary"]["text"] = special
    compile(render_latex(make_document(content_data), template))
    page = PdfReader(tmp_path / "resume.pdf").pages[0]
    text = " ".join(page.extract_text().split())
    for expected in (special, "Zoë Example-Núñez", "Acme Logistics & Sons", "Café Açúcar"):
        assert expected in text
    links = {a.get_object()["/A"]["/URI"] for a in page["/Annots"]}
    assert "mailto:zoe_example@example.com" in links
    assert "https://www.example.com/in/zoe_example" in links
    assert "https://example.com/~zoe?tab=repos&sort=name#top" in links


def test_publication_link(compile, make_document, template, config, tmp_path):
    config.sections.publications.enabled = True
    compile(render_latex(make_document(config=config), template))
    pages = PdfReader(tmp_path / "resume.pdf").pages
    links = {a.get_object()["/A"]["/URI"] for page in pages for a in page.get("/Annots", [])}
    assert "https://doi.org/10.0000/example_queues" in links
