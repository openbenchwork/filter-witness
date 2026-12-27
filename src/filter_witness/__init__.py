"""filter_witness: counterexample checker for metadata filter translations."""

from .candidates import Candidate, generate_candidates
from .checker import check_pair
from .corpus import builtin_pairs, corpus_pairs, documented_pairs
from .filters import FilterFormatError, validate_chroma_where, validate_qdrant_filter
from .models import FilterPair

__version__ = "0.1.0"

__all__ = [
    "Candidate",
    "FilterFormatError",
    "FilterPair",
    "__version__",
    "builtin_pairs",
    "check_pair",
    "corpus_pairs",
    "documented_pairs",
    "generate_candidates",
    "validate_chroma_where",
    "validate_qdrant_filter",
]
