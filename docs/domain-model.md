# Domain Model and Data Contracts — v0.3

## Principles

The application owns versioned schemas; actual career records reside in an external knowledge base (KB). Every record has a stable ID. **Canonical fields and generated prose are modeled separately.** The assembler combines them without model-generated modifications to immutable facts.

## Entity relationships

```mermaid
erDiagram
    PROFILE ||--o{ EDUCATION : has
    PROFILE ||--o{ PUBLICATION : has
    PROFILE ||--o{ EXPERIENCE : has
    EXPERIENCE ||--|{ ACHIEVEMENT : contains
    JOB_REQUIREMENT ||--o{ EVIDENCE_MATCH : matched_by
    JOB_REQUIREMENT ||--|| REQUIREMENT_COVERAGE : summarized_by
    ACHIEVEMENT ||--o{ EVIDENCE_MATCH : supports
    EDUCATION ||--o{ EVIDENCE_MATCH : supports
    RESUME_DOCUMENT ||--o{ RESUME_EXPERIENCE : includes
    RESUME_EXPERIENCE ||--|{ RESUME_BULLET : contains
    ACHIEVEMENT ||--o{ RESUME_BULLET : grounds
```

## Illustrative Pydantic contracts

These are proposed structures, not production models. Cross-record rules that types cannot express are listed under [KB validation](#kb-validation) and [Assembly invariants](#assembly-invariants).

```python
from datetime import datetime
from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

YearMonth = Annotated[str, Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')]
AchievementIds = Annotated[list[str], Field(min_length=1)]

class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')

# --- Canonical records, from the external KB ---
class ContactInfo(StrictModel):
    full_name: str
    email: str
    location: str
    phone: str | None = None
    linkedin: str | None = None
    github: str | None = None
    website: str | None = None

class Education(StrictModel):
    id: str
    institution: str
    degree: str
    field: str | None = None
    start_date: YearMonth | None = None
    end_date: YearMonth | None = None
    location: str | None = None

class Publication(StrictModel):
    id: str
    title: str
    year: int
    authors: list[str]
    venue: str | None = None
    doi: str | None = None

class Experience(StrictModel):
    id: str
    employer: str
    start_date: YearMonth
    end_date: YearMonth | None = None  # None means current
    location: str | None = None
    official_title: str
    allowed_titles: list[str] = Field(min_length=1)  # includes official_title

class Achievement(StrictModel):
    id: str
    experience_id: str
    project_id: str | None = None  # informational label; no Project entity in v1
    context: str
    action: str
    result: str | None = None
    technologies: list[str] = Field(default_factory=list)
    competencies: list[str] = Field(default_factory=list)

class CareerProfile(StrictModel):
    schema_version: str
    contact: ContactInfo
    experiences: list[Experience]
    achievements: list[Achievement]  # most significant first within each job
    education: list[Education] = Field(default_factory=list)
    publications: list[Publication] = Field(default_factory=list)

# --- Run configuration, separate from canonical facts ---
class SelectionMode(str, Enum):
    ALL = 'all'
    EXPLICIT_IDS = 'explicit_ids'
    MOST_RECENT = 'most_recent'

class SectionToggle(StrictModel):
    enabled: bool = True

class RecordSelection(StrictModel):
    enabled: bool = True
    mode: SelectionMode = SelectionMode.ALL
    ids: list[str] = Field(default_factory=list)  # explicit_ids only
    max_items: int | None = Field(default=None, ge=1)  # most_recent only

class SectionPolicies(StrictModel):
    # Experiences are not configurable: every KB experience is always shown.
    contact: SectionToggle = Field(default_factory=SectionToggle)
    education: RecordSelection = Field(default_factory=RecordSelection)
    publications: RecordSelection = Field(
        default_factory=lambda: RecordSelection(enabled=False)
    )

class SectionName(str, Enum):
    CONTACT = 'contact'
    HEADLINE = 'headline'
    SUMMARY = 'summary'
    SKILLS = 'skills'
    EXPERIENCES = 'experiences'
    EDUCATION = 'education'
    PUBLICATIONS = 'publications'

class KnowledgeBaseConfig(StrictModel):
    type: Literal['filesystem'] = 'filesystem'
    path: str

class RenderingConfig(StrictModel):
    template: str
    max_pages: int = Field(default=1, ge=1, le=2)

class BulletBudget(StrictModel):
    max_total: int = Field(default=14, ge=1)
    max_per_experience: int = Field(default=5, ge=1)

class LlmConfig(StrictModel):
    # The API key comes only from the LITELLM_API_KEY environment variable.
    base_url: str = 'http://localhost:4000/v1'
    model: str = 'GPT-OSS-20B'
    max_concurrency: int = Field(default=1, ge=1)
    timeout_seconds: int = Field(default=90, ge=1)

class RunConfig(StrictModel):
    knowledge_base: KnowledgeBaseConfig
    rendering: RenderingConfig
    llm: LlmConfig = Field(default_factory=LlmConfig)
    language: Literal['en'] = 'en'
    bullets: BulletBudget = Field(default_factory=BulletBudget)
    sections: SectionPolicies = Field(default_factory=SectionPolicies)
    section_order: list[SectionName] = Field(
        default_factory=lambda: list(SectionName)
    )

class RunRequest(StrictModel):
    job_description: str  # raw, untrusted text
    config: RunConfig

# --- JD-to-evidence processing ---
class RequirementCategory(str, Enum):
    MUST_HAVE = 'must_have'
    RESPONSIBILITY = 'responsibility'
    NICE_TO_HAVE = 'nice_to_have'

class Importance(str, Enum):  # label chosen by the LLM; code sets priority
    CRITICAL = 'critical'
    HIGH = 'high'
    MEDIUM = 'medium'
    LOW = 'low'

class JobRequirement(StrictModel):
    id: str
    description: str
    category: RequirementCategory
    priority: int = Field(ge=1, le=5)  # 5 is most important
    technologies: list[str] = Field(default_factory=list)
    expected_depth: str | None = None  # measurable level as worded in the JD; not used in ranking

class EvidenceType(str, Enum):
    DIRECT = 'direct'
    TRANSFERABLE = 'transferable'
    UNVERIFIED = 'unverified'

class EvidenceMatch(StrictModel):  # irrelevant pairs produce no match
    requirement_id: str
    record_id: str  # an achievement or education record
    evidence_type: EvidenceType
    relevance_score: float = Field(ge=0, le=1)
    rationale: str

class CoverageVerdict(str, Enum):
    DIRECT = 'direct'
    TRANSFERABLE = 'transferable'
    UNVERIFIED = 'unverified'
    MISSING = 'missing'

class RequirementCoverage(StrictModel):
    requirement_id: str
    verdict: CoverageVerdict  # strongest evidence type found
    # records with that evidence type, most relevant first
    record_ids: list[str] = Field(default_factory=list)

class FitReport(StrictModel):
    requirements: list[JobRequirement]
    matches: list[EvidenceMatch]
    coverage: list[RequirementCoverage]  # exactly one per requirement

# --- Achievement selection (deterministic) ---
class BulletKind(str, Enum):
    TARGETED = 'targeted'
    OVERALL = 'overall'

class BulletPlan(StrictModel):
    experience_id: str
    kind: BulletKind
    primary_achievement_id: str
    supporting_achievement_ids: list[str] = Field(default_factory=list)

# --- Generated content ---
class ResumeBullet(StrictModel):
    text: str
    kind: BulletKind
    primary_achievement_id: str
    supporting_achievement_ids: list[str] = Field(default_factory=list)

class GroundedText(StrictModel):
    text: str
    achievement_ids: AchievementIds

class Skill(StrictModel):
    name: str
    achievement_ids: AchievementIds

class SkillGroup(StrictModel):
    name: str
    skills: list[Skill] = Field(min_length=1)

class GeneratedExperienceContent(StrictModel):
    experience_id: str
    displayed_title: str
    bullets: list[ResumeBullet] = Field(min_length=1)

class GeneratedContent(StrictModel):  # also the format of an edited content file
    kb_snapshot_id: str | None = None  # snapshot it was generated from
    headline: GroundedText
    summary: GroundedText
    skill_groups: list[SkillGroup]
    experiences: list[GeneratedExperienceContent]

# --- Static path output ---
class SelectedCanonicalData(StrictModel):
    kb_snapshot_id: str
    contact: ContactInfo | None
    experiences: list[Experience]
    education: list[Education]
    publications: list[Publication]
    # achievement ID -> experience ID, for checking references at assembly
    achievement_index: dict[str, str]

# --- Assembled, renderer-ready document ---
class ResumeExperience(StrictModel):
    experience_id: str
    employer: str
    location: str | None = None
    start_date: YearMonth
    end_date: YearMonth | None = None
    displayed_title: str
    bullets: list[ResumeBullet] = Field(min_length=1)

class ResumeDocument(StrictModel):
    schema_version: str
    template_id: str
    template_version: str
    language: Literal['en']
    contact: ContactInfo | None
    headline: GroundedText
    summary: GroundedText
    skill_groups: list[SkillGroup]
    experiences: list[ResumeExperience]
    education: list[Education]
    publications: list[Publication]
    section_order: list[SectionName]  # rendered sections only

# --- Run outcome ---
class ErrorCode(str, Enum):
    # Setup, checked before a run starts
    INVALID_CONFIG = 'INVALID_CONFIG'
    KB_NOT_FOUND = 'KB_NOT_FOUND'
    MISSING_API_KEY = 'MISSING_API_KEY'
    # Input and KB
    INVALID_JOB_DESCRIPTION = 'INVALID_JOB_DESCRIPTION'
    INVALID_CONTENT_FILE = 'INVALID_CONTENT_FILE'
    INVALID_POLICY = 'INVALID_POLICY'
    INCOMPATIBLE_SCHEMA = 'INCOMPATIBLE_SCHEMA'
    INVALID_RECORD = 'INVALID_RECORD'
    MISSING_REQUIRED_CONTACT = 'MISSING_REQUIRED_CONTACT'
    DUPLICATE_RECORD_ID = 'DUPLICATE_RECORD_ID'
    UNKNOWN_RECORD_ID = 'UNKNOWN_RECORD_ID'
    EXPERIENCE_WITHOUT_ACHIEVEMENTS = 'EXPERIENCE_WITHOUT_ACHIEVEMENTS'
    UNSUPPORTED_TEMPLATE_SECTION = 'UNSUPPORTED_TEMPLATE_SECTION'
    # LLM stages
    LLM_REQUEST_FAILED = 'LLM_REQUEST_FAILED'
    LLM_OUTPUT_INVALID = 'LLM_OUTPUT_INVALID'
    # Selection and assembly
    BULLET_BUDGET_TOO_SMALL = 'BULLET_BUDGET_TOO_SMALL'
    MISSING_GENERATED_SECTION = 'MISSING_GENERATED_SECTION'
    UNSELECTED_RECORD_INCLUDED = 'UNSELECTED_RECORD_INCLUDED'
    INVALID_DISPLAY_TITLE = 'INVALID_DISPLAY_TITLE'
    INVALID_EVIDENCE_REFERENCE = 'INVALID_EVIDENCE_REFERENCE'
    UNSUPPORTED_SKILL = 'UNSUPPORTED_SKILL'
    # Rendering and compilation
    RENDER_FAILED = 'RENDER_FAILED'
    COMPILATION_FAILED = 'COMPILATION_FAILED'
    LAYOUT_CONSTRAINT_VIOLATION = 'LAYOUT_CONSTRAINT_VIOLATION'

class RunError(StrictModel):
    code: ErrorCode
    stage: str
    message: str
    record_ids: list[str] = Field(default_factory=list)

class RunMetadata(StrictModel):
    run_id: str
    started_at: datetime
    kb_snapshot_id: str  # content hash of the KB files
    kb_commit: str | None = None  # if the KB is a git repository
    kb_schema_version: str
    template_id: str
    template_version: str
    model_id: str | None = None

class RunResult(StrictModel):
    status: Literal['succeeded', 'failed']
    metadata: RunMetadata | None = None  # None if the KB could not be loaded
    fit_report: FitReport | None = None
    document: ResumeDocument | None = None
    content_path: str | None = None  # saved GeneratedContent, editable
    tex_path: str | None = None
    pdf_path: str | None = None  # also set when only a layout check failed
    page_count: int | None = None
    stage_seconds: dict[str, float] = Field(default_factory=dict)  # LLM stages only
    warnings: list[str] = Field(default_factory=list)
    errors: list[RunError] = Field(default_factory=list)
```

## Configuration example

Section policies live under the top-level `sections` key, in this one shape everywhere:

```yaml
knowledge_base:
  type: filesystem
  path: ../career-knowledge-base
rendering:
  template: classic
  max_pages: 1
llm:
  base_url: http://localhost:4000/v1
  model: GPT-OSS-20B
sections:
  contact: { enabled: true }
  education:
    enabled: true
    mode: explicit_ids
    ids: [edu-ufpr-bsc]
  publications: { enabled: false }
```

## Selection rules

- Selection is deterministic and applies to education and publications only.
- `all` keeps KB order. `explicit_ids` uses the listed order and fails on an unknown or repeated ID.
- `most_recent` applies `max_items` after sorting. Education sorts by end date, newest first: ongoing degrees (start date, no end date) come first and undated ones last. Publications sort by year, newest first. Ties are broken by ID, ascending.
- `ids` with a mode other than `explicit_ids`, `explicit_ids` without `ids`, or `max_items` with a mode other than `most_recent` is an `INVALID_POLICY` error.
- An enabled section with no records is omitted with a warning.
- Every experience is shown, current jobs first, then by end date and start date, newest first, with ties broken by ID.

## KB validation

1. Contact has a non-empty full name, email and location, even if the contact section is disabled.
2. IDs are unique within each record type, and no achievement shares an ID with an education record, because evidence refers to both by ID alone.
3. Every achievement belongs to an existing experience, and every experience has at least one achievement. Otherwise no grounded bullet could be written for it.
4. `official_title` is one of `allowed_titles`.
5. No end date precedes its start date.

The on-disk layout is defined in the [knowledge base contract](../specs/001-tailor-resume/contracts/knowledge-base.md).

## Assembly invariants

1. Every achievement ID cited by a bullet, skill, summary or headline exists in the KB. A bullet cites only achievements from its own experience.
2. Every KB experience appears once, with at least one bullet.
3. Employer, dates and location are copied from canonical experiences; `displayed_title` is in `allowed_titles`.
4. The contact block comes from `CareerProfile.contact`, not the JD or LLM.
5. Every education and publication item is an unmodified copy of the canonical record with the same ID.
6. Disabled and empty sections are removed from `section_order`; no unselected records appear.
7. Each selected static record appears once, in the policy-defined order.
8. Rendering may escape LaTeX and format dates/citations but may not change the meaning or value of facts.
9. KB snapshot and template version are recorded in the run metadata.

**What these do not guarantee:** the checks prove that cited achievements exist, not that the prose matches them. Prompt rules discourage unsupported numbers, technologies and scope, and offline evaluation measures them. Unsupported numbers also produce a warning. See [ADR-003](decisions/003-mvp-scope-and-grounding.md).

## Data source boundaries

The application validates external YAML/JSON against these schemas but does not commit real contact details, education, publications or achievements. Real evaluation labels live in an independent evaluation dataset repository. Search indexes, once added after the MVP, store derived embeddings and reference canonical IDs.
