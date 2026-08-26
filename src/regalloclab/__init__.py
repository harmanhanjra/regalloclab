"""RegAllocLab: verified register allocation lab."""
from .coloring import AllocResult, allocate_coloring
from .linearscan import linear_scan

__all__ = ["AllocResult", "allocate_coloring", "linear_scan"]
__version__ = "0.1.0"
