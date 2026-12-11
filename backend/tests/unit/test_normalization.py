import pytest

from app.models.enums import EmploymentType, Seniority, WorkMode
from app.normalization.classification import (
    classify_employment_type,
    classify_seniority,
    classify_work_mode,
    detect_language,
)
from app.normalization.location import city_aliases, parse_location
from app.normalization.text import html_to_text, normalize_company, normalize_title


class TestHtmlToText:
    def test_double_escaped_html(self):
        assert (
            html_to_text("&amp;lt;p&amp;gt;Hello &amp;lt;b&amp;gt;World&amp;lt;/b&amp;gt;&amp;lt;/p&amp;gt;")
            == "Hello World"
        )

    def test_lists_become_bullets_and_scripts_are_dropped(self):
        text = html_to_text("<p>Intro</p><ul><li>React</li><li>TypeScript</li></ul><script>alert(1)</script>")
        assert text == "Intro\n\n• React\n• TypeScript"
        assert "alert" not in text

    @pytest.mark.parametrize("value", [None, "", "   "])
    def test_empty_input_returns_none(self, value):
        assert html_to_text(value) is None

    def test_malformed_markup_does_not_raise(self):
        assert "text" in html_to_text("<p><div>text</p></span>-----<")


class TestNames:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("Frontend Developer (m/w/d)", "frontend developer"),
            ("Full-Stack Engineer (all genders)", "fullstack engineer"),
            ("Softwareentwickler (w/m/d) – Back-End", "softwareentwickler backend"),
            ("Software Engineer, Frontend (f/m/x)", "software engineer frontend"),
        ],
    )
    def test_normalize_title(self, raw, expected):
        assert normalize_title(raw) == expected

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("Example Software GmbH", "example software"),
            ("Musterfirma GmbH & Co. KG", "musterfirma"),
            ("Sample Labs UG (haftungsbeschränkt)", "sample labs"),
            ("ExampleCorp, Inc.", "examplecorp"),
            ("Müller AG", "muller"),
        ],
    )
    def test_normalize_company(self, raw, expected):
        assert normalize_company(raw) == expected


class TestLocation:
    def test_city_state_country(self):
        loc = parse_location("München, Bayern, Deutschland")
        assert (loc.city, loc.region, loc.country) == ("München", "Bayern", "DE")

    def test_english_alias_maps_to_canonical_city(self):
        loc = parse_location("Munich, Germany")
        assert (loc.city, loc.country) == ("München", "DE")

    def test_known_german_city_without_country(self):
        assert parse_location("Ingolstadt").country == "DE"

    def test_postcode_is_removed(self):
        assert parse_location("85049 Ingolstadt").city == "Ingolstadt"

    def test_remote_with_country(self):
        loc = parse_location("Remote - Germany")
        assert loc.country == "DE"
        assert loc.city is None
        assert loc.mentions_remote

    def test_unknown_location_stays_unknown(self):
        loc = parse_location("Remote")
        assert (loc.city, loc.country) == (None, None)

    def test_foreign_country(self):
        assert parse_location("New York, NY, United States").country == "US"

    def test_missing(self):
        assert parse_location(None).country is None

    def test_city_aliases(self):
        assert {"München", "munich", "munchen"} <= set(city_aliases("Munich"))


class TestClassification:
    def test_remote_flag(self):
        assert (
            classify_work_mode(remote_flag=True, title="Dev", location=None, tags=[], description=None)
            == WorkMode.REMOTE
        )

    def test_hybrid_beats_remote_flag(self):
        mode = classify_work_mode(remote_flag=True, title="Dev (Hybrid)", location=None, tags=[], description=None)
        assert mode == WorkMode.HYBRID

    def test_no_signal_is_unknown_not_onsite(self):
        mode = classify_work_mode(remote_flag=False, title="Dev", location="Berlin", tags=[], description="Code.")
        assert mode == WorkMode.UNKNOWN

    @pytest.mark.parametrize(
        ("title", "job_types", "expected"),
        [
            ("Werkstudent Frontend", [], EmploymentType.WORKING_STUDENT),
            ("Developer", ["fulltime permanent"], EmploymentType.FULL_TIME),
            ("Praktikum Softwareentwicklung", [], EmploymentType.INTERNSHIP),
            ("Developer", [], EmploymentType.UNKNOWN),
        ],
    )
    def test_employment_type(self, title, job_types, expected):
        assert classify_employment_type(title=title, job_types=job_types) == expected

    @pytest.mark.parametrize(
        ("title", "job_types", "expected"),
        [
            ("Junior Frontend Developer", [], Seniority.JUNIOR),
            ("Graduate Software Engineer", [], Seniority.JUNIOR),
            ("Senior Backend Engineer", [], Seniority.SENIOR),
            ("Developer", ["Mid"], Seniority.MID),
            ("International Developer", [], Seniority.UNKNOWN),
        ],
    )
    def test_seniority(self, title, job_types, expected):
        assert classify_seniority(title=title, job_types=job_types) == expected

    def test_language_detection(self):
        german = "Wir suchen dich für unser Team. Du hast Erfahrung mit React und bist motiviert. " * 3
        english = "We are looking for you to join our team. You have experience with React and you are motivated. " * 3
        assert detect_language(german) == "de"
        assert detect_language(english) == "en"
        assert detect_language("too short") is None
