"""ClinicalTrials.gov REST API v2 client (official, public, no key required).

Docs: https://clinicaltrials.gov/data-api/api
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import requests

from ..models import ClinicalTrial
from .api_client import ApiClient, ApiError
from .base import AlternativeSource

API_BASE = "https://clinicaltrials.gov/api/v2"
STUDY_URL = "https://clinicaltrials.gov/study/{nct}"

VALID_STATUSES = {
    "RECRUITING", "NOT_YET_RECRUITING", "ACTIVE_NOT_RECRUITING", "COMPLETED",
    "ENROLLING_BY_INVITATION", "SUSPENDED", "TERMINATED", "WITHDRAWN", "UNKNOWN",
}


class ClinicalTrialsApiError(ApiError):
    pass


def parse_study(study: dict[str, Any]) -> ClinicalTrial:
    ps = study.get("protocolSection", {})
    ident = ps.get("identificationModule", {})
    status = ps.get("statusModule", {})
    design = ps.get("designModule", {})
    cond = ps.get("conditionsModule", {})
    arms = ps.get("armsInterventionsModule", {})
    sponsor = ps.get("sponsorCollaboratorsModule", {})
    desc = ps.get("descriptionModule", {})
    locs = ps.get("contactsLocationsModule", {})

    nct = ident.get("nctId", "")
    interventions = [
        f"{i.get('type', '').title()}: {i.get('name', '')}".strip(": ")
        for i in arms.get("interventions", []) or []
    ]
    countries = sorted({loc.get("country") for loc in locs.get("locations", []) or [] if loc.get("country")})
    enrollment = (design.get("enrollmentInfo") or {}).get("count")

    return ClinicalTrial(
        nct_id=nct,
        title=ident.get("briefTitle", ""),
        official_title=ident.get("officialTitle", ""),
        status=status.get("overallStatus", ""),
        phases=design.get("phases", []) or [],
        study_type=design.get("studyType", ""),
        conditions=cond.get("conditions", []) or [],
        interventions=interventions,
        sponsor=(sponsor.get("leadSponsor") or {}).get("name", ""),
        start_date=(status.get("startDateStruct") or {}).get("date", ""),
        completion_date=(status.get("completionDateStruct") or {}).get("date", ""),
        enrollment=int(enrollment) if isinstance(enrollment, (int, float)) else None,
        countries=countries,
        summary=(desc.get("briefSummary") or "").strip(),
        source="clinicaltrials.gov",
        source_url=STUDY_URL.format(nct=nct) if nct else "",
    )


class ClinicalTrialsGovSource(AlternativeSource):
    name = "clinicaltrials.gov"
    data_type = "trials"

    def __init__(self, user_agent: str, timeout: float = 30.0, session: requests.Session | None = None, max_retries: int = 2):
        self.client = ApiClient(user_agent, timeout=timeout, max_retries=max_retries, session=session)
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = self.client.session

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            return self.client.get_json(f"{API_BASE}{path}", params)
        except ApiError as exc:
            raise ClinicalTrialsApiError(str(exc)) from exc

    def close(self) -> None:
        self.client.close()

    def search(self, query: str = "", condition: str = "", limit: int = 20, **filters) -> list[ClinicalTrial]:
        """Search studies.

        filters: ``status`` (e.g. "RECRUITING" or list), ``intervention``, ``location``, ``sponsor``.
        Defaults ``condition`` to "cancer" when neither query nor condition is given.
        """
        if limit <= 0:
            return []
        if not query and not condition:
            condition = "cancer"
        params: dict[str, Any] = {"format": "json", "pageSize": min(max(limit, 1), 1000), "countTotal": "true"}
        if query:
            params["query.term"] = query
        if condition:
            params["query.cond"] = condition
        if filters.get("intervention"):
            params["query.intr"] = filters["intervention"]
        if filters.get("location"):
            params["query.locn"] = filters["location"]
        if filters.get("sponsor"):
            params["query.spons"] = filters["sponsor"]
        status = filters.get("status")
        if status:
            statuses = [status] if isinstance(status, str) else list(status)
            statuses = [s.upper() for s in statuses if s.upper() in VALID_STATUSES]
            if statuses:
                params["filter.overallStatus"] = ",".join(statuses)

        trials: list[ClinicalTrial] = []
        while len(trials) < limit:
            data = self._get("/studies", params)
            batch = data.get("studies", [])
            trials.extend(parse_study(s) for s in batch)
            token = data.get("nextPageToken")
            if not batch or not token or token == params.get("pageToken"):
                break
            params["pageToken"] = token
            params["pageSize"] = min(1000, limit - len(trials))
        return trials[:limit]

    def get_by_ids(self, ids: list[str]) -> list[ClinicalTrial]:
        unique_ids = list(dict.fromkeys(i.upper() for i in ids))
        if len(unique_ids) <= 1:
            out: list[ClinicalTrial] = []
            for nct in unique_ids:
                data = self._get(f"/studies/{nct}", {"format": "json"})
                if data:
                    out.append(parse_study(data))
            return out

        def _fetch_one(nct: str) -> ClinicalTrial | None:
            data = self._get(f"/studies/{nct}", {"format": "json"})
            return parse_study(data) if data else None

        with ThreadPoolExecutor(max_workers=min(5, len(unique_ids))) as pool:
            results = list(pool.map(_fetch_one, unique_ids))
        return [r for r in results if r is not None]
