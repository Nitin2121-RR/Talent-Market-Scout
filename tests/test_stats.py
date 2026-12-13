"""
Tests for app/stats.py

Covers: dedupe, salary_stats, confidence_score, and confidence thresholds.
"""
import pytest
from app.stats import dedupe, salary_stats, confidence_score


# ---------------------------------------------------------------------------
# dedupe
# ---------------------------------------------------------------------------

def _posting(id_, title, company):
    return {"id": id_, "title": title, "company": {"display_name": company}}


class TestDedupe:
    def test_removes_duplicate_ids(self):
        postings = [_posting("1", "SWE", "Acme"), _posting("1", "SWE", "Acme")]
        assert len(dedupe(postings)) == 1

    def test_keeps_unique_ids(self):
        postings = [_posting("1", "SWE", "Acme"), _posting("2", "SWE", "Beta")]
        assert len(dedupe(postings)) == 2

    def test_empty_input(self):
        assert dedupe([]) == []

    def test_fallback_key_on_missing_id(self):
        p1 = {"title": "analyst", "company": {"display_name": "Corp"}}
        p2 = {"title": "analyst", "company": {"display_name": "Corp"}}
        p3 = {"title": "analyst", "company": {"display_name": "Other"}}
        result = dedupe([p1, p2, p3])
        assert len(result) == 2


# ---------------------------------------------------------------------------
# salary_stats
# ---------------------------------------------------------------------------

class TestSalaryStats:
    def test_no_salary_data(self):
        stats = salary_stats([{"title": "dev"}])
        assert stats["count"] == 0
        assert stats["min"] is None

    def test_basic_stats(self):
        postings = [
            {"salary_min": 60000, "salary_max": 80000},
            {"salary_min": 80000, "salary_max": 100000},
            {"salary_min": 100000, "salary_max": 120000},
        ]
        stats = salary_stats(postings)
        assert stats["count"] == 3
        assert stats["min"] == 70000.0
        assert stats["max"] == 110000.0
        assert stats["median"] == 90000.0

    def test_partial_salary(self):
        postings = [{"salary_min": 50000}, {"salary_max": 90000}]
        stats = salary_stats(postings)
        assert stats["count"] == 2

    def test_empty(self):
        assert salary_stats([])["count"] == 0


# ---------------------------------------------------------------------------
# confidence_score
# ---------------------------------------------------------------------------

class TestConfidenceScore:
    def test_zero_on_empty(self):
        assert confidence_score([]) == 0.0

    def test_low_confidence_no_salary(self):
        postings = [{"title": "dev"}] * 5
        score = confidence_score(postings)
        assert score < 0.5

    def test_high_confidence_many_with_salary(self):
        postings = [{"salary_min": 80000, "salary_max": 100000}] * 50
        score = confidence_score(postings)
        assert score >= 0.9

    def test_score_between_0_and_1(self):
        postings = [{"salary_min": 70000}] * 10
        score = confidence_score(postings)
        assert 0.0 <= score <= 1.0
