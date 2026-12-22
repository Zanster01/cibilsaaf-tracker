"""CIBILSaaf Tracker - 4-bureau diff + dispute deadline / compensation clock.

Synthetic / fictional data only. Never feed it a real credit report or PAN.
"""
from .core import (BUREAUS, Account, DisputeClock, DiffEntry, canonical_lender,
                   load_accounts, diff_accounts, dispute_clocks, compensation)

__version__ = "0.1.0"
__all__ = ["BUREAUS", "Account", "DisputeClock", "DiffEntry", "canonical_lender",
           "load_accounts", "diff_accounts", "dispute_clocks", "compensation",
           "__version__"]
