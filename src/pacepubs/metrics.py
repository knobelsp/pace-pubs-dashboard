"""
metrics.py

Bibliometric calculations - currently just the h-index, computed over
an arbitrary set of citation counts (works for a full archive or any
filtered subset).
"""


def compute_h_index(citation_counts):
    """
    Standard h-index: the largest h such that h papers have at least
    h citations each.
    """
    sorted_counts = sorted((int(c) for c in citation_counts if c is not None),
                           reverse=True)
    h = 0
    for i, c in enumerate(sorted_counts, start=1):
        if c >= i:
            h = i
        else:
            break
    return h