import pytest

from resume_tailor.reports import find_unsupported_numbers, render_review


@pytest.fixture
def check(make_document, content_data, snapshot):
    """Numbers reported for one text citing one achievement with the given result."""

    def run(text, result="", section="bullet", years=None):
        achievements = {a.id: a for a in snapshot.profile.achievements}
        cited = achievements["ach-acme-orders"]
        cited.context = cited.action = "x"
        cited.result = result
        for name in ("headline", "summary"):
            content_data[name] = {"text": "x", "achievement_ids": [cited.id]}
        for job in content_data["experiences"]:
            for bullet in job["bullets"]:
                bullet["text"] = "x"
        if section == "bullet":
            content_data["experiences"][0]["bullets"][0]["text"] = text
        else:
            content_data[section]["text"] = text
        found = find_unsupported_numbers(
            make_document(content_data), snapshot.profile.achievements, years
        )
        return [n.number for n in found]

    return run


@pytest.mark.parametrize(
    "text, source, unsupported",
    [
        ("Cut costs by 77%", "Cut costs", ["77"]),
        ("Cut costs by 77%", "Cut costs by 77%", []),
        ("Led 3 teams", "Led three teams", []),
        ("Led 3 teams", "Led Three teams", []),
        ("Led 12 teams", "Led twelve teams", []),
        ("Served 2,000 users", "Served 2000 users", []),
        ("Served 2000 users", "Served 2,000 users", []),
        ("Served 1,234,567 users", "Served 1234567 users", []),
        ("Uptime of 99.9%", "Uptime of 99%", ["99.9"]),
        ("Uptime of 99.9%.", "Uptime of 99.9%", []),
        ("Went from 10 to 20, then 30.", "Went from 10 to 20", ["30"]),
        ("Python 3.1", "Python 3.10", ["3.1"]),
        ("Led three teams", "Led teams", []),  # only digits are checked
        ("No numbers", "", []),
    ],
)
def test_bullet_numbers(check, text, source, unsupported):
    assert check(text, source) == unsupported


def test_calculated_years_count_in_the_summary_only(check):
    text = "Engineer with 9 years of experience"
    assert check(text, section="summary", years=9) == []
    assert check(text, section="summary", years=8) == ["9"]
    assert check(text, section="headline", years=9) == ["9"]
    assert check(text, section="bullet", years=9) == ["9"]


def test_technology_names_are_sources(check, snapshot):
    snapshot.profile.achievements[0].technologies.append("ISO 27001")
    assert check("Prepared an ISO 27001 audit") == []


def test_example_content_has_no_unsupported_numbers(make_document, snapshot):
    assert find_unsupported_numbers(make_document(), snapshot.profile.achievements, None) == []


def test_review_shows_text_beside_sources(make_document, content_data, snapshot):
    content_data["experiences"][0]["bullets"][0]["text"] += " Saved 77%."
    document = make_document(content_data)
    numbers = find_unsupported_numbers(document, snapshot.profile.achievements, None)
    assert "exp-acme" in numbers[0].warning and "77" in numbers[0].warning
    review = render_review(document, snapshot.profile.achievements, numbers)
    assert "not automatically verified" in review
    for text in (
        content_data["headline"]["text"],
        content_data["summary"]["text"],
        content_data["experiences"][3]["bullets"][0]["text"],
        "Cut p95 latency from 900 ms to 200 ms",
        "ach-cafe-stock",
        "Introduced a simple stock list for perishable goods",
        "Result: not recorded",
    ):
        assert text in review
    assert review.count("77 does not appear") == 1
    assert snapshot.profile.contact.email not in review
