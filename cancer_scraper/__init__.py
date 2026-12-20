"""Smart Web Automation for Cancer Research Data Collection.

A layered data-collection system that:
  1. tries plain HTTP requests,
  2. falls back to a real (headless) browser for dynamic pages,
  3. detects blocks / Cloudflare challenges / rate limits and stops retrying,
  4. falls back to official biomedical APIs (ClinicalTrials.gov, PubMed,
     Europe PMC, ChEMBL, and OpenFDA) for equivalent structured data.
"""

__version__ = "1.0.0"
