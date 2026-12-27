"""Build a resume from written content: assembly, reports, LaTeX and PDF. Uses no LLM."""

from datetime import date

from resume_tailor.assembly import assemble, load_static_data, years_of_experience
from resume_tailor.domain.config import RunConfig
from resume_tailor.domain.content import GeneratedContent
from resume_tailor.kb import KbSnapshot
from resume_tailor.rendering.latex import Template, render_latex
from resume_tailor.rendering.pdf import check_page_limit, compile_pdf
from resume_tailor.reports import find_unsupported_numbers, render_review
from resume_tailor.runs import Run


def build_resume(
    run: Run,
    content: GeneratedContent,
    snapshot: KbSnapshot,
    config: RunConfig,
    template: Template,
    today: date,
) -> None:
    """Write each file as soon as it is ready, so a later failure keeps the earlier ones."""
    result = run.result
    run.save_content(content)
    if content.kb_snapshot_id not in (None, snapshot.snapshot_id):
        result.warnings.append("The career data has changed since this content was generated.")

    achievements = snapshot.profile.achievements
    static = load_static_data(snapshot, config.sections)
    document, warnings = assemble(content, static, achievements, config, template)
    result.document = document
    result.warnings += warnings

    years = years_of_experience(snapshot.profile.experiences, today)
    unsupported = find_unsupported_numbers(document, achievements, years)
    result.warnings += [number.warning for number in unsupported]
    run.write("review.md", render_review(document, achievements, unsupported))

    tex_path = run.write("resume.tex", render_latex(document, template))
    result.tex_path = str(tex_path)
    result.page_count = compile_pdf(tex_path)
    result.pdf_path = str(tex_path.with_suffix(".pdf"))
    check_page_limit(result.page_count, config.rendering.max_pages)
