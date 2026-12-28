"""Load, validate and hash the career knowledge base. Nothing here writes to it."""

import hashlib
import subprocess
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

from pydantic import ValidationError

from resume_tailor.domain.base import StrictModel
from resume_tailor.domain.records import (
    Achievement,
    CareerProfile,
    ContactInfo,
    Education,
    Experience,
    Publication,
)
from resume_tailor.domain.run import ErrorCode, ResumeTailorError
from resume_tailor.yaml_io import YamlFormatError, describe, parse_yaml

SCHEMA_VERSION = "1"
STAGE = "kb loading"
REQUIRED_CONTACT = ("full_name", "email", "location")

Record = TypeVar("Record", bound=StrictModel)


@dataclass(frozen=True)
class KbSnapshot:
    """The career data as read once at the start of a run."""

    profile: CareerProfile
    snapshot_id: str
    commit: str | None


def _error(code: ErrorCode, message: str, ids: Iterable[str] = ()) -> ResumeTailorError:
    return ResumeTailorError(code, STAGE, message, list(ids))


def load_kb(path: Path) -> KbSnapshot:
    files = _read_files(path)
    data = {name: _parse(name, content) for name, content in files.items()}

    header = data.get("kb.yaml")
    version = header.get("schema_version") if isinstance(header, dict) else None
    if str(version) != SCHEMA_VERSION:
        raise _error(
            ErrorCode.INCOMPATIBLE_SCHEMA,
            f'kb.yaml must contain schema_version: "{SCHEMA_VERSION}"; found {version!r}',
        )

    contact = _load_contact(data.get("contact.yaml"))
    experiences: list[Experience] = []
    achievements: list[Achievement] = []
    for name, record in data.items():
        if name.startswith("experiences/"):
            experience, nested = _load_experience(name, record)
            experiences.append(experience)
            achievements.extend(nested)
    if not experiences:
        raise _error(ErrorCode.INVALID_RECORD, "experiences/ must contain at least one YAML file")

    profile = CareerProfile(
        schema_version=SCHEMA_VERSION,
        contact=contact,
        experiences=experiences,
        achievements=achievements,
        education=_load_list("education.yaml", data.get("education.yaml"), Education),
        publications=_load_list("publications.yaml", data.get("publications.yaml"), Publication),
    )
    validate_profile(profile)
    return KbSnapshot(profile, _snapshot_id(files), _git_commit(path))


def _read_files(path: Path) -> dict[str, bytes]:
    """Read every relevant file once, so later changes cannot affect the run."""
    candidates = [path / f"{n}.yaml" for n in ("kb", "contact", "education", "publications")]
    folder = path / "experiences"
    if folder.is_dir():
        candidates += sorted(
            f
            for f in folder.iterdir()
            if f.suffix in {".yaml", ".yml"} and not f.name.startswith(".")
        )
    files = {}
    for file in candidates:
        name = file.relative_to(path).as_posix()
        try:
            files[name] = file.read_bytes()
        except FileNotFoundError:
            continue
        except OSError as error:
            raise _error(
                ErrorCode.INVALID_RECORD, f"{name} cannot be read: {error.strerror}"
            ) from error
    return files


def _parse(name: str, content: bytes) -> Any:
    try:
        return parse_yaml(content)
    except YamlFormatError as error:
        raise _error(ErrorCode.INVALID_RECORD, f"{name}: {error}") from error


def _load_contact(data: Any) -> ContactInfo:
    if data is not None and not isinstance(data, dict):
        raise _error(ErrorCode.INVALID_RECORD, "contact.yaml must contain named fields")
    data = data or {}
    missing = [f for f in REQUIRED_CONTACT if not str(data.get(f) or "").strip()]
    if missing:
        raise _error(
            ErrorCode.MISSING_REQUIRED_CONTACT, f"contact.yaml needs: {', '.join(missing)}"
        )
    return _record("contact.yaml", data, ContactInfo)


def _record[Record: StrictModel](name: str, data: Any, model: type[Record]) -> Record:
    record_id = data.get("id") if isinstance(data, dict) else None
    try:
        return model.model_validate(data)
    except ValidationError as error:
        label = f"{name} ({record_id})" if record_id else name
        ids = [str(record_id)] if record_id else []
        raise _error(ErrorCode.INVALID_RECORD, f"{label}: {describe(error)}", ids) from error


def _load_experience(name: str, data: Any) -> tuple[Experience, list[Achievement]]:
    if not isinstance(data, dict):
        raise _error(ErrorCode.INVALID_RECORD, f"{name} must contain one job with named fields")
    fields = {key: value for key, value in data.items() if key != "achievements"}
    experience = _record(name, fields, Experience)
    nested = data.get("achievements") or []
    if not isinstance(nested, list) or not all(isinstance(item, dict) for item in nested):
        raise _error(
            ErrorCode.INVALID_RECORD, f"{name}: achievements must be a list", [experience.id]
        )
    achievements = []
    for item in nested:
        if "experience_id" in item:
            raise _error(
                ErrorCode.INVALID_RECORD,
                f"{name}: remove experience_id; an achievement belongs to the job it is listed in",
                [str(item.get("id"))],
            )
        achievements.append(_record(name, item | {"experience_id": experience.id}, Achievement))
    return experience, achievements


def _load_list[Record: StrictModel](name: str, data: Any, model: type[Record]) -> list[Record]:
    if data is None:
        return []
    if not isinstance(data, list):
        raise _error(ErrorCode.INVALID_RECORD, f"{name} must contain a list")
    return [_record(name, item, model) for item in data]


def validate_profile(profile: CareerProfile) -> None:
    """Check the rules in docs/domain-model.md that involve more than one field."""
    for kind, records in (
        ("job", profile.experiences),
        ("achievement", profile.achievements),
        ("education", profile.education),
        ("publication", profile.publications),
        # Evidence refers to either kind by ID alone.
        ("achievement and education", [*profile.achievements, *profile.education]),
    ):
        repeated = [id for id, count in Counter(r.id for r in records).items() if count > 1]
        if repeated:
            raise _error(ErrorCode.DUPLICATE_RECORD_ID, f"Repeated {kind} ID", repeated)

    jobs = {e.id for e in profile.experiences}
    orphans = [a.id for a in profile.achievements if a.experience_id not in jobs]
    if orphans:
        raise _error(
            ErrorCode.UNKNOWN_RECORD_ID, "Achievement belongs to a job that does not exist", orphans
        )

    empty = sorted(jobs - {a.experience_id for a in profile.achievements})
    if empty:
        raise _error(
            ErrorCode.EXPERIENCE_WITHOUT_ACHIEVEMENTS, "Every job needs an achievement", empty
        )

    untitled = [e.id for e in profile.experiences if e.official_title not in e.allowed_titles]
    if untitled:
        raise _error(
            ErrorCode.INVALID_RECORD, "official_title must be one of allowed_titles", untitled
        )

    reversed_dates = [
        r.id
        for r in [*profile.experiences, *profile.education]
        if r.start_date and r.end_date and r.end_date < r.start_date
    ]
    if reversed_dates:
        raise _error(ErrorCode.INVALID_RECORD, "end_date is before start_date", reversed_dates)


def _snapshot_id(files: dict[str, bytes]) -> str:
    digest = hashlib.sha256()
    for name in sorted(files):
        # Lengths keep the boundary between names and contents unambiguous.
        for part in (name.encode(), files[name]):
            digest.update(len(part).to_bytes(8, "big") + part)
    return digest.hexdigest()


def _git_commit(path: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None
