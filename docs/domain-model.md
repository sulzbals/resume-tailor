# Domain Model and Data Contracts — v0.2

## Principles

The application owns versioned schemas; actual career records reside in an external knowledge-base repository. Every record has a stable ID. **Canonical fields and generated prose are modeled separately.** The assembler combines them without model-generated modifications to immutable facts.

## Entity relationships

```mermaid
erDiagram
    PROFILE ||--o{ EDUCATION : has
    PROFILE ||--o{ PUBLICATION : has
    PROFILE ||--o{ EXPERIENCE : has
    EXPERIENCE ||--o{ ACHIEVEMENT : contains
    JOB_REQUIREMENT ||--o{ EVIDENCE_MATCH : matched_by
    ACHIEVEMENT ||--o{ EVIDENCE_MATCH : supports
    RESUME_DOCUMENT ||--o{ RESUME_EXPERIENCE : includes
    RESUME_EXPERIENCE ||--o{ RESUME_BULLET : contains
    ACHIEVEMENT ||--o{ RESUME_BULLET : grounds
```

## Illustrative Pydantic contracts

These are proposed structures, not executable production models. Dates are represented as `YYYY-MM`; the implementation should validate their format and chronology.

```python
from enum import Enum
from pydantic import BaseModel, Field

class EvidenceType(str, Enum):
    DIRECT = 'direct'
    TRANSFERABLE = 'transferable'
    UNVERIFIED = 'unverified'
    MISSING = 'missing'

# Canonical, external KB
class ContactInfo(BaseModel):
    full_name: str
    email: str
    location: str
    phone: str | None = None
    linkedin: str | None = None
    github: str | None = None
    website: str | None = None

class Education(BaseModel):
    id: str
    institution: str
    degree: str
    field: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    location: str | None = None

class Publication(BaseModel):
    id: str
    title: str
    year: int
    authors: list[str]
    venue: str | None = None
    doi: str | None = None

class Experience(BaseModel):
    id: str
    employer: str
    start_date: str
    end_date: str | None = None
    location: str | None = None
    official_title: str
    allowed_titles: list[str]

class Achievement(BaseModel):
    id: str
    experience_id: str
    project_id: str | None = None
    context: str
    action: str
    result: str | None = None
    technologies: list[str] = Field(default_factory=list)
    competencies: list[str] = Field(default_factory=list)
    evidence_notes: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

class CareerProfile(BaseModel):
    contact: ContactInfo
    experiences: list[Experience]
    achievements: list[Achievement]
    education: list[Education]
    publications: list[Publication]

# JD-to-evidence processing
class JobRequirement(BaseModel):
    id: str
    description: str
    category: str  # must_have, responsibility, nice_to_have
    priority: int = Field(ge=1, le=5)
    technologies: list[str] = Field(default_factory=list)
    expected_depth: str | None = None

class EvidenceMatch(BaseModel):
    requirement_id: str
    achievement_id: str
    evidence_type: EvidenceType
    relevance_score: float = Field(ge=0, le=1)
    rationale: str

# Resume selection config, separate from canonical facts
class RecordSelection(BaseModel):
    enabled: bool = True
    mode: str = 'all'  # all, explicit_ids, most_recent
    ids: list[str] = Field(default_factory=list)
    max_items: int | None = None

class ResumeSelectionPolicy(BaseModel):
    contact_enabled: bool = True
    experiences: RecordSelection = Field(default_factory=RecordSelection)
    education: RecordSelection = Field(default_factory=RecordSelection)
    publications: RecordSelection = Field(
        default_factory=lambda: RecordSelection(enabled=False)
    )
    section_order: list[str] = Field(default_factory=lambda: [
        'contact', 'headline', 'summary', 'skills',
        'experiences', 'education', 'publications'
    ])

# Dynamic content
class ResumeBullet(BaseModel):
    text: str
    primary_achievement_id: str
    supporting_achievement_ids: list[str] = Field(default_factory=list)

class GeneratedExperienceContent(BaseModel):
    experience_id: str
    displayed_title: str
    bullets: list[ResumeBullet]

class GeneratedContent(BaseModel):
    headline: str
    summary: str
    skill_groups: dict[str, list[str]]
    experiences: list[GeneratedExperienceContent]

# Assembled, renderer-ready document. Canonical data is copied, not rewritten.
class ResumeExperience(BaseModel):
    experience_id: str
    employer: str
    location: str | None = None
    start_date: str
    end_date: str | None = None
    displayed_title: str
    bullets: list[ResumeBullet]

class ResumeDocument(BaseModel):
    template_id: str
    contact: ContactInfo | None
    headline: str
    summary: str
    skill_groups: dict[str, list[str]]
    experiences: list[ResumeExperience]
    education: list[Education]
    publications: list[Publication]
    section_order: list[str]
```

## Selection policy examples

```yaml
sections:
  contact: { enabled: true }
  education:
    enabled: true
    mode: explicit_ids
    ids: [edu-ufpr-bsc]
  publications: { enabled: false }
```

Selection must be deterministic. An `explicit_ids` policy fails if any ID is missing; `most_recent` requires stable tie-breaking by ID and a defined date rule. An enabled section with zero entries can be explicitly omitted or rendered empty according to template configuration; choose and document one behavior per template.

## Assembly invariants

1. All generated bullets resolve to canonical achievements; all `experience_id` values resolve to experiences.
2. Employer, dates and location are copied from canonical experiences; `displayed_title` is in `allowed_titles`.
3. The contact block comes from `CareerProfile.contact`, not the JD or LLM.
4. Every education and publication item resolves to the canonical record with the same ID, with all source fields intact before display formatting.
5. Disabled sections do not appear in `ResumeDocument.section_order`; no unselected records may appear.
6. Each selected static record appears once in the policy-defined order.
7. Generated numeric/technology claims are supported by achievement evidence; no unsupported JD skills may be inserted.
8. Rendering may escape LaTeX and format dates/citations but may not change the meaning or value of facts.
9. External KB manifest and template version are recorded in the run metadata, enabling reproducibility.

## Data source boundaries

The application validates external YAML/JSON against these schemas but does not commit real contact details, education, publications or achievements. Search indexes store derived embeddings and reference canonical IDs. Real evaluation labels live in an independent evaluation dataset repository.
