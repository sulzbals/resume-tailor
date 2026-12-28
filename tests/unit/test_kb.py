import subprocess

import pytest

from resume_tailor.domain.records import CareerProfile
from resume_tailor.kb import load_kb, validate_profile
from tests.conftest import EXAMPLES

ACME = "experiences/01-acme.yaml"


def test_loads_jobs_in_file_order_with_nested_achievements(snapshot):
    profile = snapshot.profile
    assert [e.id for e in profile.experiences] == [
        "exp-acme",
        "exp-globex",
        "exp-initech",
        "exp-cafe",
    ]
    assert [a.id for a in profile.achievements][:2] == ["ach-acme-orders", "ach-acme-queue"]
    assert profile.achievements[0].experience_id == "exp-acme"
    assert profile.contact.full_name == "Zoë Example-Núñez"
    assert (len(profile.education), len(profile.publications)) == (3, 2)


def test_large_profile_has_50_achievements():
    assert len(load_kb(EXAMPLES / "knowledge-base-50").profile.achievements) == 50


def test_optional_files_and_unrelated_files(kb_dir):
    (kb_dir / "education.yaml").unlink()
    (kb_dir / "publications.yaml").write_text("")
    (kb_dir / "notes.txt").write_text("ignored")
    (kb_dir / "experiences" / ".hidden.yaml").write_text("ignored: true")
    profile = load_kb(kb_dir).profile
    assert profile.education == [] and profile.publications == []


def test_snapshot_id_is_stable_and_follows_content(kb_dir):
    first = load_kb(kb_dir).snapshot_id
    assert first == load_kb(kb_dir).snapshot_id == load_kb(EXAMPLES / "knowledge-base").snapshot_id
    (kb_dir / "notes.txt").write_text("not read, so not hashed")
    assert load_kb(kb_dir).snapshot_id == first
    path = kb_dir / ACME
    path.write_text(path.read_text("utf-8") + "# comment\n", "utf-8")
    second = load_kb(kb_dir).snapshot_id
    assert second != first
    path.rename(kb_dir / "experiences" / "00-acme.yaml")
    assert load_kb(kb_dir).snapshot_id != second


def test_records_the_git_commit(kb_dir):
    assert load_kb(kb_dir).commit is None
    for args in (
        ["init", "-q"],
        [
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "x",
        ],
    ):
        subprocess.run(["git", "-C", str(kb_dir), *args], check=True)
    head = subprocess.run(
        ["git", "-C", str(kb_dir), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    )
    assert load_kb(kb_dir).commit == head.stdout.strip()


def test_loading_never_writes(kb_dir):
    def state():
        return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in kb_dir.rglob("*") if p.is_file()}

    before = state()
    load_kb(kb_dir)
    assert state() == before


@pytest.mark.parametrize("text", [None, "", 'schema_version: "2"', "other: 1", "- 1"])
def test_incompatible_schema(kb_dir, fails_with, text):
    if text is None:
        (kb_dir / "kb.yaml").unlink()
    else:
        (kb_dir / "kb.yaml").write_text(text)
    with fails_with("INCOMPATIBLE_SCHEMA"):
        load_kb(kb_dir)


@pytest.mark.parametrize("field", ["full_name", "email", "location"])
@pytest.mark.parametrize("value", [None, "", "  ", "missing"])
def test_missing_required_contact(kb_dir, edit_yaml, fails_with, field, value):
    def change(data):
        if value == "missing":
            del data[field]
        else:
            data[field] = value

    edit_yaml(kb_dir / "contact.yaml", change)
    with fails_with("MISSING_REQUIRED_CONTACT") as caught:
        load_kb(kb_dir)
    assert field in caught.value.error.message


def test_missing_contact_file(kb_dir, fails_with):
    (kb_dir / "contact.yaml").unlink()
    with fails_with("MISSING_REQUIRED_CONTACT"):
        load_kb(kb_dir)


@pytest.mark.parametrize(
    "file, change, record",
    [
        (ACME, lambda d: d.update(nickname="x"), "exp-acme"),
        (ACME, lambda d: d.pop("employer"), "exp-acme"),
        (ACME, lambda d: d.update(official_title="Boss"), "exp-acme"),
        (ACME, lambda d: d.update(end_date="2020-01"), "exp-acme"),
        (ACME, lambda d: d["achievements"][0].pop("action"), "ach-acme-orders"),
        (ACME, lambda d: d["achievements"][0].update(experience_id="exp-acme"), "ach-acme-orders"),
        ("education.yaml", lambda d: d[1].update(end_date="2010-01"), "edu-example-bsc"),
        ("publications.yaml", lambda d: d[0].update(year="soon"), "pub-queues"),
    ],
)
def test_invalid_record_names_the_record(kb_dir, edit_yaml, fails_with, file, change, record):
    edit_yaml(kb_dir / file, change)
    with fails_with("INVALID_RECORD", record):
        load_kb(kb_dir)


@pytest.mark.parametrize(
    "text",
    ["a: [", "- just\n- a list", "id: a\nid: b", b"employer: \xff\xfe"],
    ids=["syntax", "shape", "repeated key", "encoding"],
)
def test_unreadable_file_is_named(kb_dir, fails_with, text):
    (kb_dir / ACME).write_bytes(text if isinstance(text, bytes) else text.encode())
    with fails_with("INVALID_RECORD") as caught:
        load_kb(kb_dir)
    assert "01-acme.yaml" in caught.value.error.message


def test_no_jobs(kb_dir, fails_with):
    for path in (kb_dir / "experiences").iterdir():
        path.unlink()
    with fails_with("INVALID_RECORD"):
        load_kb(kb_dir)


def test_duplicate_ids(kb_dir, edit_yaml, fails_with):
    edit_yaml(
        kb_dir / "experiences/02-globex.yaml",
        lambda d: d["achievements"][0].update(id="ach-acme-orders"),
    )
    with fails_with("DUPLICATE_RECORD_ID", "ach-acme-orders"):
        load_kb(kb_dir)


def test_education_cannot_share_an_achievement_id(kb_dir, edit_yaml, fails_with):
    edit_yaml(kb_dir / "education.yaml", lambda d: d[0].update(id="ach-acme-orders"))
    with fails_with("DUPLICATE_RECORD_ID", "ach-acme-orders"):
        load_kb(kb_dir)


@pytest.mark.parametrize(
    "change", [lambda d: d.pop("achievements"), lambda d: d.update(achievements=[])]
)
def test_job_without_achievements(kb_dir, edit_yaml, fails_with, change):
    edit_yaml(kb_dir / ACME, change)
    with fails_with("EXPERIENCE_WITHOUT_ACHIEVEMENTS", "exp-acme"):
        load_kb(kb_dir)


def test_achievement_of_an_unknown_job(snapshot, fails_with):
    data = snapshot.profile.model_dump()
    data["achievements"][0]["experience_id"] = "exp-unknown"
    with fails_with("UNKNOWN_RECORD_ID", "ach-acme-orders"):
        validate_profile(CareerProfile.model_validate(data))
