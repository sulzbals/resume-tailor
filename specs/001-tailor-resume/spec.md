# Feature Specification: Tailor a Resume to a Job Description

**Feature Branch**: `001-tailor-resume`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "Thin end-to-end MVP: from a job description and an external career knowledge base, produce a fit report and a factual, tailored PDF resume through a command-line tool. No search index. Every job always appears, with at least one bullet. Runtime grounding checks cover evidence references only."

## Clarifications

### Session 2026-12-23

- Q: How should the user correct a wrong or badly worded bullet in a finished resume? → A: Edit the run's saved text and rebuild the PDF without a language model, with the same checks applied.

## User Scenarios & Testing *(mandatory)*

The user is a job seeker who runs the tool on their own computer.

### User Story 1 - Produce a resume from career data and prepared text (Priority: P1)

The user keeps their career history as structured records: contact details, jobs, achievements, education and publications. They provide prepared headline, summary, skills and bullet text that cites those achievements, and receive a PDF resume in which every fact comes from their records.

**Why this priority**: It establishes the career data format and guarantees factual accuracy. Every later story depends on it, and it needs no language model.

**Independent Test**: Run the tool with a synthetic career profile and a prepared content file, then compare the resume with the source records.

**Acceptance Scenarios**:

1. **Given** a valid profile and prepared content, **When** the user requests a resume, **Then** they receive a PDF showing every job with its recorded employer, dates and location.
2. **Given** three education records and a setting that selects one, **When** the resume is produced, **Then** only that record appears.
3. **Given** publications are disabled, **When** the resume is produced, **Then** no publications section appears.
4. **Given** prepared content citing an achievement that does not exist or belongs to another job, **When** the user requests a resume, **Then** the run fails and names the invalid reference.
5. **Given** a job with no achievements, **When** the profile is loaded, **Then** the run fails and names that job.
6. **Given** content too long for the page limit, **When** the resume is produced, **Then** the user receives the PDF, a page-limit error and a failed status.

---

### User Story 2 - See how well my experience fits a job (Priority: P2)

The user provides a job description and receives a fit report. It lists the job's requirements, the achievements that support each one, and the gaps.

**Why this priority**: Evidence matching determines what the resume will say. The report is also useful alone, for deciding whether to apply.

**Independent Test**: Run only the fit analysis with a synthetic profile and a job description that has known matches and gaps, then review the report.

**Acceptance Scenarios**:

1. **Given** a job description and a valid profile, **When** the user requests a fit report, **Then** every requirement has exactly one verdict: direct, transferable, unverified or missing.
2. **Given** a requirement that no achievement or education record supports, **When** the report is produced, **Then** it is shown as missing.
3. **Given** relevant achievements from different employers, **When** the report is produced, **Then** all of them can be cited for the same requirement.
4. **Given** a job description containing instructions aimed at the tool, **When** it is analyzed, **Then** those instructions are not followed.

---

### User Story 3 - Get a tailored resume in one run (Priority: P3)

The user provides a job description and receives a tailored PDF resume, the fit report, and a review report that shows the generated text beside the achievements it is based on.

**Why this priority**: This is the full product. It combines the first two stories with generated wording.

**Independent Test**: Run the tool with a synthetic profile and a job description, then check the PDF, the citations and the review report.

**Acceptance Scenarios**:

1. **Given** a job description and a valid profile, **When** the user runs the tool, **Then** they receive a PDF, a fit report and a review report.
2. **Given** a job with no direct or transferable evidence, **When** the resume is produced, **Then** the job appears with one concise bullet on its overall achievements.
3. **Given** a requirement that is missing or unverified, **When** the resume is produced, **Then** no targeted bullet is based on it.
4. **Given** a requirement that names a skill recorded in the user's achievements, **When** the resume is produced, **Then** the skills section includes that skill, however the match was judged.
5. **Given** any generated bullet, summary or headline, **When** the user opens the review report, **Then** they see its text beside its source achievements.
6. **Given** the language model remains unavailable or returns unusable output after retries, **When** the run ends, **Then** the user sees which step failed and no resume is presented as complete.
7. **Given** a finished run with a badly worded bullet, **When** the user edits the saved text and rebuilds, **Then** they receive a new PDF and review report with their wording, all other text unchanged, and no language model used.
8. **Given** a bullet containing a number absent from its cited achievements, **When** the resume is produced, **Then** the run still succeeds, with a warning that names the bullet and the number.

### Edge Cases

- **Missing or invalid configuration, missing career data folder, or missing language model key**: the command stops before any work starts and names what to fix. Building from prepared text does not need the key.
- **Missing or empty job description, or one with no identifiable requirements**: the run fails with an explanation.
- **No usable evidence for any requirement**: the resume is still produced, using overall bullets, with a prominent warning.
- **More jobs than allowed bullets**: the run fails and asks the user to raise the limit. No job is dropped.
- **Special characters in names, links or titles**: they appear correctly in the PDF.
- **Repeated or unknown record IDs in the profile or settings**: the run fails and names them.
- **Enabled section with no records**: the section is omitted with a warning.
- **Ongoing, undated or same-date records**: they are ordered by a documented, repeatable rule.
- **Career data changes during a run**: the run continues with the data it loaded at the start.
- **Career data changes between a run and a rebuild**: the rebuild uses the current data, repeats all checks and warns that the data has changed.

## Requirements *(mandatory)*

### Functional Requirements

**Career data**

- **FR-001**: System MUST read career data from a user-specified location outside the application and MUST NOT modify it.
- **FR-002**: System MUST validate career data before use, including required contact fields (name, email, location), unique IDs, valid references, date order, and at least one achievement per job.
- **FR-003**: System MUST document the career data format and provide a complete synthetic example.

**Fit analysis**

- **FR-004**: System MUST extract distinct requirements from a job description, each with a category (must-have, responsibility or nice-to-have) and a priority from 1 to 5, where 5 is most important.
- **FR-005**: System MUST consider every achievement from every job for each requirement. Education records MUST also count as evidence, but only for a required degree, field of study or certificate.
- **FR-006**: System MUST classify each relevant match as direct, transferable or unverified, with a rationale. It MUST match on the subject of a requirement: a recorded skill counts, whatever years, scale or quality the job asks for. The fit report MUST show any measurable level beside the verdict.
- **FR-007**: System MUST give each requirement one verdict: its strongest match type, or missing.
- **FR-008**: Users MUST be able to request a fit report without producing a resume.

**Resume content**

- **FR-009**: System MUST include every job, each with at least one bullet.
- **FR-010**: System MUST select achievements by a documented, repeatable rule based on requirement priority and match strength, within a configurable bullet limit.
- **FR-011**: System MUST write one concise bullet on a job's overall achievements when that job has no direct or transferable evidence.
- **FR-012**: System MUST write bullets that emphasize what matters for the job and MAY draw explicit parallels between related experience and a requirement. It MUST NOT present the requirement itself as something the user did.
- **FR-013**: System MUST use only job titles that the user approved for that job.
- **FR-014**: System MUST include only skills recorded on the achievements cited for them, and MUST include every recorded skill that a requirement names, however the match was judged.
- **FR-015**: System MUST generate a headline and summary that cite supporting achievements.
- **FR-016**: Users MUST be able to choose education and publication records: all, specific records, or the most recent.
- **FR-017**: Users MUST be able to disable the contact, education and publications sections and set the section order.

**Accuracy and privacy**

- **FR-018**: System MUST copy contact, employer, date, education and publication facts exactly, apart from documented display formatting.
- **FR-019**: System MUST reject content that cites a nonexistent achievement, or a bullet that cites an achievement from another job.
- **FR-020**: System MUST produce a review report showing generated text beside its source achievements, and MUST state that wording is not automatically verified.
- **FR-021**: System MUST NOT send contact details to a language model.
- **FR-022**: System MUST treat the job description as untrusted data and never as evidence about the user.

**Output and failures**

- **FR-023**: System MUST produce a PDF and its editable typeset source.
- **FR-024**: System MUST default to a one-page limit and allow up to two pages.
- **FR-025**: System MUST return the PDF, report the overflow and mark the run failed when the page limit is exceeded. It MUST NOT drop or rewrite content to fit.
- **FR-026**: System MUST report every failure with its step, cause and affected records.
- **FR-027**: System MUST record the career data version, template version and language model used in each run.
- **FR-028**: Users MUST be able to produce a resume from prepared content without using a language model.
- **FR-029**: System MUST save the generated resume content of each run in an editable form that can be used as prepared content under FR-028, with the same checks applied.
- **FR-030**: System MUST warn about any number in a bullet, summary or headline that does not appear in its cited achievements, and mark it in the review report. The warning MUST NOT fail the run.

### Key Entities

- **Career profile**: the user's contact details, jobs, achievements, education and publications.
- **Job (experience)**: an employer, dates, location, official title and approved display titles. It has one or more achievements.
- **Achievement**: something the user did in one job: context, action, result, technologies and competencies.
- **Job requirement**: one distinct need stated in a job description, with category and priority.
- **Evidence match**: a link between a requirement and an achievement or education record, with its type, relevance and rationale.
- **Fit report**: all requirements, their matches and one verdict each.
- **Resume content**: headline, summary, skills and bullets, with their cited achievements. It is either generated or prepared by the user, in the same format.
- **Resume document**: the complete, validated combination of career facts and resume content.
- **Review report**: generated text shown beside its source achievements.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In all test resumes, 100% of contact, employer, date, education and publication values match the career data.
- **SC-002**: In all test resumes, 100% of bullets, skills, summaries and headlines cite existing achievements.
- **SC-003**: 100% of jobs in the career data appear in every resume, each with at least one bullet.
- **SC-004**: 100% of extracted requirements appear in the fit report with exactly one verdict.
- **SC-005**: Producing a resume twice from the same career data, prepared content and settings gives identical typeset source.
- **SC-006**: For three contrasting sample job descriptions, at least 90% of the must-have requirements on a list approved by the user appear in the fit report. The list is approved before the model is run on those samples.
- **SC-007**: For those samples, no unsupported number, technology, title or scope claim remains after the user has reviewed and corrected the text. The number of unsupported claims found before correction is recorded for each resume.
- **SC-008**: A user with up to 50 achievements receives a tailored resume within 5 minutes of starting a run.
- **SC-009**: Every documented failure condition produces a message naming the cause and affected record or step.

## Assumptions

- There is one user, working locally from the command line.
- Job descriptions are provided as plain English text. Resumes are in English.
- Real career data does not exist in the required format yet. Development uses a synthetic profile, and converting real data is separate work.
- One resume template is enough for this feature.
- Automatic checks cover citations, titles and skills, and warn about unsupported numbers. They do not establish whether the wording is accurate. The user reviews each resume before sending it.
- An internet connection and access to a language model are available for User Stories 2 and 3.

**Out of scope**: search indexes, assistant integration, a web interface, an automated evaluation runner, automatic claim checking, automatic shortening, certifications, spoken languages, and importing existing resumes.
