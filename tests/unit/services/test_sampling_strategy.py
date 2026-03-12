"""
Unit tests for Sampling Strategy.

Tests adaptive page sampling for Gemini cross-validation.
"""

from src.services.sampling_strategy import calculate_sample_interval, get_sample_pages


class TestSamplingStrategy:
    """Test cases for adaptive sampling."""

    def test_interval_very_short_doc(self):
        """Docs <= 5 pages: sample every page."""
        assert calculate_sample_interval(1) == 1
        assert calculate_sample_interval(3) == 1
        assert calculate_sample_interval(5) == 1

    def test_interval_short_doc(self):
        """Docs 6-15 pages: every 3rd."""
        assert calculate_sample_interval(6) == 3
        assert calculate_sample_interval(10) == 3
        assert calculate_sample_interval(15) == 3

    def test_interval_medium_doc(self):
        """Docs 16-50 pages: every 5th."""
        assert calculate_sample_interval(16) == 5
        assert calculate_sample_interval(30) == 5
        assert calculate_sample_interval(50) == 5

    def test_interval_large_doc(self):
        """Docs 51-100 pages: every 7th."""
        assert calculate_sample_interval(51) == 7
        assert calculate_sample_interval(75) == 7
        assert calculate_sample_interval(100) == 7

    def test_interval_very_large_doc(self):
        """Docs > 100 pages: every 10th."""
        assert calculate_sample_interval(101) == 10
        assert calculate_sample_interval(500) == 10

    def test_sample_pages_empty(self):
        """Empty doc returns no pages."""
        assert get_sample_pages(0) == []

    def test_sample_pages_single(self):
        """Single page doc returns just page 1."""
        assert get_sample_pages(1) == [1]

    def test_sample_pages_all_sampled(self):
        """Short doc samples every page."""
        assert get_sample_pages(3) == [1, 2, 3]
        assert get_sample_pages(5) == [1, 2, 3, 4, 5]

    def test_sample_pages_every_3rd(self):
        """10-page doc samples every 3rd."""
        pages = get_sample_pages(10)
        assert pages == [1, 4, 7, 10]

    def test_sample_pages_every_5th(self):
        """25-page doc samples every 5th."""
        pages = get_sample_pages(25)
        assert pages == [1, 6, 11, 16, 21]

    def test_sample_pages_always_includes_first(self):
        """First page is always sampled."""
        for total in [1, 5, 10, 50, 100, 200]:
            pages = get_sample_pages(total)
            assert pages[0] == 1
