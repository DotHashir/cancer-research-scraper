# Contributing

Thank you for your interest in contributing to **Smart Web Automation for Cancer Research Data Collection**!

## Development Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
```

## Running Tests

All automated tests run offline using mocked HTTP responses and fake fetchers/sources:

```bash
python -m pytest -v
```

Please make sure all tests pass before opening a pull request.

## Ethical & Scope Guidelines

- Keep `robots.txt` compliance enabled by default (`CRS_RESPECT_ROBOTS=1`).
- Do **not** add anti-bot evasion, fingerprint spoofing, or CAPTCHA-solving logic.
- When a site blocks or rate-limits automated access, fall back cleanly to official public biomedical APIs.

## Pull Request Checklist

1. Create a focused feature or bugfix branch from `main`.
2. Add or update unit/integration tests under `tests/` for your changes.
3. Update `README.md` or `docs/` if you add new CLI options, environment variables, or endpoints.
4. Confirm `python -m pytest -v` passes with zero failures.
