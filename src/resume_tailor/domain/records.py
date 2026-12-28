"""Canonical career records, copied from the external knowledge base."""

from pydantic import Field

from resume_tailor.domain.base import StrictModel, YearMonth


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

    @property
    def period(self) -> str:
        if self.end_date:
            return f"{self.start_date} to {self.end_date}" if self.start_date else self.end_date
        return f"{self.start_date} to present" if self.start_date else "not recorded"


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
