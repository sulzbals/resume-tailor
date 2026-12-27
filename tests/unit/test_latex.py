import pytest

from resume_tailor.domain.config import RunConfig
from resume_tailor.rendering.latex import escape, format_month, load_template, render_latex


@pytest.mark.parametrize(
    "text, expected",
    [
        ("R&D 50% $5 #1 a_b", r"R\&D 50\% \$5 \#1 a\_b"),
        ("{x}", r"\{x\}"),
        ("\\input{/etc/passwd}", r"\textbackslash{}input\{/etc/passwd\}"),
        ("~^", r"\textasciitilde{}\textasciicircum{}"),
        ("Zoë Núñez – C#", "Zoë Núñez – C\\#"),
        ("two\n\nlines\t here ", "two lines here"),
    ],
)
def test_escaping(text, expected):
    assert escape(text) == expected


def test_months():
    assert format_month("2021-03") == "Mar 2021"
    assert format_month("1999-12") == "Dec 1999"


def test_document_values_are_escaped(make_document, template, content_data):
    content_data["summary"]["text"] = r"100% \textbf{bold} & more"
    tex = render_latex(make_document(content_data), template)
    assert r"100\% \textbackslash{}textbf\{bold\} \& more" in tex
    assert r"Acme Logistics \& Sons" in tex
    assert "Café Açúcar" in tex


def test_dates(make_document, template):
    tex = render_latex(make_document(), template)
    assert "Mar 2021 – Present" in tex
    assert "Sep 2018 – Feb 2021" in tex


@pytest.mark.parametrize(
    "start, end, expected",
    [
        ("2022-09", None, "Sep 2022 – Present"),
        (None, "2018-07", "Jul 2018"),
        (None, None, None),
    ],
)
def test_education_dates(make_document, template, start, end, expected):
    document = make_document()
    document.education[0].start_date = start
    document.education[0].end_date = end
    tex = render_latex(document, template)
    education = tex[tex.index(r"\section{Education}") :]
    assert (expected in education) if expected else ("20" not in education)


def test_only_listed_sections_are_rendered(make_document, template, config):
    tex = render_latex(make_document(), template)
    assert "Education" in tex and "Computer Science" in tex
    assert "Artificial Intelligence" not in tex  # not selected
    assert "Publications" not in tex

    sections = {
        "contact": {"enabled": False},
        "education": {"enabled": False},
        "publications": {"enabled": True},
    }
    config = RunConfig.model_validate(config.model_dump() | {"sections": sections})
    tex = render_latex(make_document(config=config), template)
    assert "example.com" not in tex and "Education" not in tex
    assert r"50\% Faster \& Simpler" in tex and "Sam Sample" in tex


def test_sections_follow_the_document_order(make_document, template):
    document = make_document()
    document.section_order.reverse()
    tex = render_latex(document, template)
    assert tex.index(r"\section{Education}") < tex.index(r"\section{Experience}")
    assert tex.index(r"\section{Experience}") < tex.index(r"\section{Skills}")


def test_achievement_ids_are_not_visible(make_document, template):
    tex = render_latex(make_document(), template)
    assert "ach-" not in tex and "exp-" not in tex


def test_same_input_gives_identical_output(make_document, template):
    assert render_latex(make_document(), template) == render_latex(make_document(), template)


def test_unprintable_character(make_document, template, content_data, fails_with):
    content_data["summary"]["text"] = "bad \x07 bell"
    with fails_with("RENDER_FAILED"):
        render_latex(make_document(content_data), template)


def test_broken_template(make_document, template, fails_with):
    template.source = r"\VAR{document.no_such_field}"
    with fails_with("RENDER_FAILED"):
        render_latex(make_document(), template)


def test_unknown_template(fails_with):
    with fails_with("INVALID_CONFIG"):
        load_template("../classic")
