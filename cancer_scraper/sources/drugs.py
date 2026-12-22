"""Cancer-drug sources: ChEMBL (EMBL-EBI) and OpenFDA drug labels."""

from __future__ import annotations

import os
from typing import Any

from ..models import CancerDrug
from .api_client import ApiClient
from .base import AlternativeSource

CHEMBL = "https://www.ebi.ac.uk/chembl/api/data"
OPENFDA = "https://api.fda.gov/drug/label.json"
GENERIC_CONDITION_WORDS = {"cancer", "cancers", "tumor", "tumors", "tumour", "tumours", "neoplasm",
                           "neoplasms", "carcinoma", "malignancy", "malignant", "advanced", "metastatic"}


def _phase(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def chembl_condition_filter(condition: str) -> dict[str, str]:
    """Translate a free-text condition into a ChEMBL drug_indication filter.

    EFO terms say "breast carcinoma" rather than "breast cancer", so generic words are
    dropped and the specific part is matched; a bare "cancer" matches MeSH "Neoplasms".
    """
    words = [w for w in condition.lower().split() if w not in GENERIC_CONDITION_WORDS]
    if words:
        return {"efo_term__icontains": " ".join(words)}
    return {"mesh_heading__icontains": "neoplasm"}


# --------------------------------------------------------------------------- ChEMBL
def parse_chembl_molecule(m: dict[str, Any]) -> CancerDrug:
    syns = m.get("molecule_synonyms") or []
    name = m.get("pref_name") or m.get("molecule_chembl_id", "")
    norm = CancerDrug.normalise(name)
    return CancerDrug(
        name=norm,
        chembl_id=m.get("molecule_chembl_id", ""),
        brand_names=sorted({s["molecule_synonym"] for s in syns
                            if s.get("molecule_synonym") and s.get("syn_type") == "TRADE_NAME"
                            and CancerDrug.normalise(s["molecule_synonym"]) != norm}),
        synonyms=sorted({s["molecule_synonym"] for s in syns
                         if s.get("molecule_synonym") and s.get("syn_type") != "TRADE_NAME"})[:15],
        molecule_type=m.get("molecule_type") or "",
        max_phase=_phase(m.get("max_phase")),
        first_approval=str(m.get("first_approval") or ""),
        atc_codes=m.get("atc_classifications") or [],
        boxed_warning="Yes (black box warning)" if str(m.get("black_box_warning")) == "1" else "",
        sources=["chembl"],
        source_url=f"https://www.ebi.ac.uk/chembl/compound_report_card/{m.get('molecule_chembl_id', '')}/",
    )


def format_indications(items: list[dict[str, Any]], top: int = 15) -> list[str]:
    best: dict[str, float] = {}
    for d in items:
        term = d.get("efo_term") or d.get("mesh_heading")
        if term:
            best[term] = max(best.get(term, 0.0), _phase(d.get("max_phase_for_ind")) or 0.0)
    ordered = sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))
    return [f"{t} (phase {int(p)})" if p else t for t, p in ordered[:top]]


class ChEMBLSource(AlternativeSource):
    name = "chembl"
    data_type = "drugs"

    def __init__(self, user_agent: str, **kw):
        self.client = ApiClient(user_agent, min_interval=0.1, **kw)
        self._parents: dict[str, str] = {}

    def _enrich(self, drug: CancerDrug) -> CancerDrug:
        # Salts (e.g. "osimertinib mesylate") share pharmacology with their parent molecule.
        cid = self._parents.get(drug.chembl_id, drug.chembl_id)
        mech = self.client.get_json(f"{CHEMBL}/mechanism.json", {"parent_molecule_chembl_id": cid, "limit": 20})
        drug.mechanisms = list(dict.fromkeys(m["mechanism_of_action"] for m in mech.get("mechanisms", []) if m.get("mechanism_of_action")))
        ind = self.client.get_json(f"{CHEMBL}/drug_indication.json", {"parent_molecule_chembl_id": cid, "limit": 200})
        drug.indications = format_indications(ind.get("drug_indications", []))
        return drug

    def _enrich_many(self, drugs: list[CancerDrug]) -> list[CancerDrug]:
        """Batch mechanism & indication lookups across multiple drugs in 2 API calls instead of 2*N."""
        if len(drugs) <= 1:
            return [self._enrich(d) for d in drugs]
        parent_ids = list(dict.fromkeys(
            self._parents.get(d.chembl_id, d.chembl_id) for d in drugs if d.chembl_id
        ))
        if not parent_ids:
            return drugs
        ids_csv = ",".join(parent_ids)
        mech_rows = self.client.get_json(
            f"{CHEMBL}/mechanism.json",
            {"parent_molecule_chembl_id__in": ids_csv, "limit": max(len(parent_ids) * 20, 100)},
        ).get("mechanisms", [])
        ind_rows = self.client.get_json(
            f"{CHEMBL}/drug_indication.json",
            {"parent_molecule_chembl_id__in": ids_csv, "limit": max(len(parent_ids) * 100, 300)},
        ).get("drug_indications", [])

        mechs_by_cid: dict[str, list[str]] = {}
        for m in mech_rows:
            cid = m.get("parent_molecule_chembl_id") or m.get("molecule_chembl_id")
            moa = m.get("mechanism_of_action")
            if cid and moa:
                mechs_by_cid.setdefault(cid, []).append(moa)

        inds_by_cid: dict[str, list[dict[str, Any]]] = {}
        for row in ind_rows:
            cid = row.get("parent_molecule_chembl_id") or row.get("molecule_chembl_id")
            if cid:
                inds_by_cid.setdefault(cid, []).append(row)

        for d in drugs:
            cid = self._parents.get(d.chembl_id, d.chembl_id)
            d.mechanisms = list(dict.fromkeys(mechs_by_cid.get(cid, [])))
            d.indications = format_indications(inds_by_cid.get(cid, []))
        return drugs

    def _molecules(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        mols = self.client.get_json(f"{CHEMBL}/molecule.json", params).get("molecules", [])
        self._remember_parents(mols)
        return mols

    def _remember_parents(self, mols: list[dict[str, Any]]) -> None:
        for m in mols:
            parent = (m.get("molecule_hierarchy") or {}).get("parent_chembl_id")
            if parent and m.get("molecule_chembl_id"):
                self._parents[m["molecule_chembl_id"]] = parent

    def search(self, query: str = "", condition: str = "", limit: int = 10, **filters) -> list[CancerDrug]:
        approved_only = filters.get("approved_only", False)
        if query:
            exact = self.get_by_ids([query])   # an exact name / synonym match wins over fuzzy search
            if exact:
                if approved_only:
                    return [d for d in exact if (d.max_phase or 0) >= 4]
                return exact
            mols = self.client.get_json(f"{CHEMBL}/molecule/search.json", {"q": query, "limit": max(limit * 2, 10)}).get("molecules", [])
            self._remember_parents(mols)
            # collapse salts onto their parent molecule
            seen, unique = set(), []
            for m in mols:
                key = self._parents.get(m.get("molecule_chembl_id"), m.get("molecule_chembl_id"))
                if key not in seen:
                    seen.add(key)
                    unique.append(m)
            mols = unique
        else:
            params = {"limit": min(max(limit * 25, 100), 300), **chembl_condition_filter(condition or "cancer")}
            if approved_only:
                params["max_phase_for_ind"] = 4
            inds = self.client.get_json(f"{CHEMBL}/drug_indication.json", params).get("drug_indications", [])
            # rank molecules by highest phase reached for this condition
            ranked: dict[str, float] = {}
            for d in inds:
                mid = d.get("parent_molecule_chembl_id") or d.get("molecule_chembl_id")
                if mid:
                    ranked[mid] = max(ranked.get(mid, 0.0), _phase(d.get("max_phase_for_ind")) or 0.0)
            ids = [m for m, _ in sorted(ranked.items(), key=lambda kv: -kv[1])][: limit * 2]
            mols = self._molecules({"molecule_chembl_id__in": ",".join(ids), "limit": len(ids)}) if ids else []
            order = {m: i for i, m in enumerate(ids)}
            mols.sort(key=lambda m: order.get(m.get("molecule_chembl_id"), 1e9))
        drugs = [parse_chembl_molecule(m) for m in mols if m.get("pref_name")]
        if approved_only:
            drugs = [d for d in drugs if (d.max_phase or 0) >= 4]
        return self._enrich_many(drugs[:limit])

    def get_by_ids(self, ids: list[str]) -> list[CancerDrug]:
        parsed: list[CancerDrug] = []
        for raw in dict.fromkeys(ids):
            key = raw.strip()
            if key.upper().startswith("CHEMBL"):
                mols = self._molecules({"molecule_chembl_id": key.upper()})
            else:
                mols = self._molecules({"pref_name__iexact": key, "limit": 1}) or self._molecules(
                    {"molecule_synonyms__molecule_synonym__iexact": key, "limit": 1})
            if mols:
                parsed.append(parse_chembl_molecule(mols[0]))
        return self._enrich_many(parsed)

    def close(self) -> None:
        self.client.close()


# --------------------------------------------------------------------------- OpenFDA
def parse_fda_label(r: dict[str, Any]) -> CancerDrug:
    of = r.get("openfda") or {}
    name = (of.get("generic_name") or of.get("substance_name") or of.get("brand_name") or ["UNKNOWN"])[0]
    generic = {CancerDrug.normalise(g) for g in of.get("generic_name", []) + of.get("substance_name", [])}
    set_id = (of.get("spl_set_id") or [r.get("set_id", "")])[0]
    def _first(k: str) -> str:
        return " ".join((r.get(k) or [""])[0].split())

    return CancerDrug(
        name=CancerDrug.normalise(name),
        brand_names=sorted({b.title() for b in of.get("brand_name", []) if CancerDrug.normalise(b) not in generic}),
        fda_indications=_first("indications_and_usage")[:1500],
        boxed_warning=_first("boxed_warning")[:1000],
        manufacturer=", ".join(of.get("manufacturer_name", [])[:2]),
        routes=[x.title() for x in of.get("route", [])],
        pharm_classes=of.get("pharm_class_epc", []),
        sources=["openfda"],
        source_url=f"https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid={set_id}" if set_id else "",
    )


class OpenFDASource(AlternativeSource):
    name = "openfda"
    data_type = "drugs"

    def __init__(self, user_agent: str, api_key: str | None = None, **kw):
        self.api_key = api_key or os.environ.get("OPENFDA_API_KEY")
        # 240 requests/minute without key
        self.client = ApiClient(user_agent, min_interval=0.26, **kw)

    def close(self) -> None:
        self.client.close()

    @staticmethod
    def _clean_term(value: str) -> str:
        return value.replace('"', "").strip()

    def _search(self, expr: str, limit: int) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"search": expr, "limit": min(limit, 100)}
        if self.api_key:
            params["api_key"] = self.api_key
        return self.client.get_json(OPENFDA, params).get("results", [])

    def search(self, query: str = "", condition: str = "", limit: int = 10, **filters) -> list[CancerDrug]:
        clauses = []
        clean_q = self._clean_term(query)
        clean_c = self._clean_term(condition) or "cancer"
        if clean_q:
            clauses.append(f'(openfda.generic_name:"{clean_q}" OR openfda.brand_name:"{clean_q}")')
        clauses.append(f'indications_and_usage:"{clean_c}"')
        results = self._search(" AND ".join(clauses), limit * 3)
        drugs: dict[str, CancerDrug] = {}
        for r in results:
            d = parse_fda_label(r)
            drugs.setdefault(d.name, d)
        return list(drugs.values())[:limit]

    def get_by_ids(self, ids: list[str]) -> list[CancerDrug]:
        out = []
        for name in dict.fromkeys(i for i in ids if not i.upper().startswith("CHEMBL")):
            clean_name = self._clean_term(name)
            if not clean_name:
                continue
            norm = CancerDrug.normalise(clean_name)
            results = self._search(f'openfda.generic_name:"{clean_name}"', 10)
            if not results:
                continue
            exact = [r for r in results if norm in [CancerDrug.normalise(g) for g in (r.get("openfda") or {}).get("generic_name", [])]]
            d = parse_fda_label((exact or results)[0])
            d.name = norm  # keep the requested name so records merge cleanly
            out.append(d)
        return out
