from .base import AlternativeSource
from .clinicaltrials import ClinicalTrialsGovSource
from .drugs import ChEMBLSource, OpenFDASource
from .papers import EuropePMCSource, PubMedSource


def default_sources(user_agent: str) -> list[AlternativeSource]:
    """All built-in sources, in priority order within each data type."""
    return [
        ClinicalTrialsGovSource(user_agent),
        PubMedSource(user_agent),
        EuropePMCSource(user_agent),
        ChEMBLSource(user_agent),
        OpenFDASource(user_agent),
    ]


__all__ = ["AlternativeSource", "ClinicalTrialsGovSource", "PubMedSource", "EuropePMCSource",
           "ChEMBLSource", "OpenFDASource", "default_sources"]
