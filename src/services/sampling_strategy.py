"""
Adaptive Page Sampling Strategy.

Determines which pages to send to Gemini for cross-validation
based on document length. Shorter docs get sampled more frequently.
"""

from typing import List


def calculate_sample_interval(total_pages: int) -> int:
    """Calculate adaptive sampling interval based on document length.

    Shorter documents are sampled more frequently to ensure quality.
    Longer documents use wider intervals to control API costs.

    Args:
        total_pages: Total number of pages in the document

    Returns:
        Interval between sampled pages (e.g., 5 means every 5th page)
    """
    if total_pages <= 5:
        return 1
    elif total_pages <= 15:
        return 3
    elif total_pages <= 50:
        return 5
    elif total_pages <= 100:
        return 7
    else:
        return 10


def get_sample_pages(total_pages: int) -> List[int]:
    """Get 1-indexed page numbers to sample.

    Always includes page 1. Returns pages at adaptive intervals.

    Args:
        total_pages: Total number of pages in the document

    Returns:
        List of 1-indexed page numbers to sample

    Examples:
        >>> get_sample_pages(3)
        [1, 2, 3]
        >>> get_sample_pages(10)
        [1, 4, 7, 10]
        >>> get_sample_pages(25)
        [1, 6, 11, 16, 21]
    """
    if total_pages <= 0:
        return []

    interval = calculate_sample_interval(total_pages)
    return list(range(1, total_pages + 1, interval))
