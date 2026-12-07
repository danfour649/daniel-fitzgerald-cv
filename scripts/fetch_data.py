#!/usr/bin/env python3
"""Fetch bibliographic and network data for the CV site.

Reads data/publications.seed.json (the list of DOIs that make up the
publication record) and writes normalized snapshots to data/raw/:

  pubmed.json            PubMed records (authors, affiliations, abstract, MeSH)
  openalex_works.json    OpenAlex works (author IDs, institutions, FWCI, topics,
                         citations by year)
  europepmc.json         Europe PMC citation counts + year/journal of every
                         citing article
  semanticscholar.json   Semantic Scholar counts and TL;DR summaries
  coauthors.json         OpenAlex profiles of co-authors, their top
                         collaborators (for 2nd-degree connections)
  institutions.json      Institution geo-coordinates
  world-110m.json        Natural Earth country outlines (TopoJSON, world-atlas)

Responses are cached in .cache/ so re-runs are fast; pass --refresh to
ignore the cache. Only public, unauthenticated scholarly APIs are used.

Usage:  python3 scripts/fetch_data.py [--refresh]
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys
import time
import xml.etree.ElementTree as ET

import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CACHE = ROOT / ".cache"
SEED = ROOT / "data" / "publications.seed.json"

REFRESH = "--refresh" in sys.argv
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "academic-cv-site-builder/1.0 (static site generator)"

OPENALEX = "https://api.openalex.org"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
S2 = "https://api.semanticscholar.org/graph/v1"
WORLD_ATLAS = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json"

# Minimum seconds between requests per host (be a polite API citizen).
_RATE = {"api.openalex.org": 0.12, "eutils.ncbi.nlm.nih.gov": 0.4,
         "www.ebi.ac.uk": 0.15, "api.semanticscholar.org": 1.2}
_last: dict[str, float] = {}


def _throttle(url: str) -> None:
    host = url.split("/")[2]
    wait = _RATE.get(host, 0.1) - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()


def http(url: str, *, method: str = "GET", json_body=None, as_text=False):
    """GET/POST with on-disk cache and retry/backoff."""
    key = hashlib.sha1((method + url + json.dumps(json_body, sort_keys=True)).encode()).hexdigest()
    path = CACHE / key
    if path.exists() and not REFRESH:
        body = path.read_text(encoding="utf-8")
        return body if as_text else json.loads(body)
    for attempt in range(6):
        _throttle(url)
        try:
            r = SESSION.request(method, url, json=json_body, timeout=60)
        except requests.RequestException as exc:  # network hiccup
            print(f"  ! {exc}; retrying", file=sys.stderr)
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            delay = min(60, 2 ** (attempt + 1))
            print(f"  ! HTTP {r.status_code} for {url[:90]}; sleeping {delay}s", file=sys.stderr)
            time.sleep(delay)
            continue
        r.raise_for_status()
        CACHE.mkdir(exist_ok=True)
        path.write_text(r.text, encoding="utf-8")
        return r.text if as_text else r.json()
    raise RuntimeError(f"giving up on {url}")


def short_id(openalex_id: str | None) -> str | None:
    return openalex_id.rsplit("/", 1)[-1] if openalex_id else None


def dump(name: str, obj) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False, sort_keys=False) + "\n",
                            encoding="utf-8")
    print(f"  wrote data/raw/{name}")


# --------------------------------------------------------------------- OpenAlex
def fetch_openalex_works(dois: list[str]) -> dict:
    out = {}
    for doi in dois:
        w = http(f"{OPENALEX}/works/doi:{requests.utils.quote(doi, safe='/():')}")
        out[doi] = {
            "id": short_id(w["id"]),
            "title": w.get("display_name"),
            "publication_date": w.get("publication_date"),
            "type": w.get("type"),
            "ids": {k: v for k, v in (w.get("ids") or {}).items() if k in ("pmid", "pmcid", "mag", "openalex")},
            "source": ((w.get("primary_location") or {}).get("source") or {}).get("display_name"),
            "publisher": ((w.get("primary_location") or {}).get("source") or {}).get("host_organization_name"),
            "open_access": w.get("open_access"),
            "best_oa_url": (w.get("best_oa_location") or {}).get("landing_page_url"),
            "cited_by_count": w.get("cited_by_count"),
            "counts_by_year": w.get("counts_by_year"),
            "fwci": w.get("fwci"),
            "citation_normalized_percentile": w.get("citation_normalized_percentile"),
            "cited_by_percentile_year": w.get("cited_by_percentile_year"),
            "referenced_works_count": w.get("referenced_works_count"),
            "biblio": w.get("biblio"),
            "primary_topic": _topic(w.get("primary_topic")),
            "topics": [_topic(t) for t in (w.get("topics") or [])],
            "keywords": [{"name": k.get("display_name"), "score": k.get("score")} for k in (w.get("keywords") or [])],
            "funders": [f.get("display_name") for f in (w.get("funders") or [])],
            "authorships": [{
                "position": a.get("author_position"),
                "raw_author_name": a.get("raw_author_name"),
                "is_corresponding": a.get("is_corresponding"),
                "author": {"id": short_id(a["author"].get("id")), "name": a["author"].get("display_name"),
                           "orcid": a["author"].get("orcid")},
                "institutions": [{"id": short_id(i.get("id")), "name": i.get("display_name"),
                                  "country": i.get("country_code"), "type": i.get("type"), "ror": i.get("ror")}
                                 for i in a.get("institutions") or []],
                "raw_affiliations": a.get("raw_affiliation_strings") or [],
            } for a in w.get("authorships") or []],
        }
        print(f"  OpenAlex {doi} -> {out[doi]['id']} ({out[doi]['cited_by_count']} cites)")
    return out


def _topic(t):
    if not t:
        return None
    return {"name": t.get("display_name"), "score": t.get("score"),
            "subfield": (t.get("subfield") or {}).get("display_name"),
            "field": (t.get("field") or {}).get("display_name"),
            "domain": (t.get("domain") or {}).get("display_name")}


def is_daniel(name: str | None) -> bool:
    """Daniel A. Fitzgerald — NOT Kate D. Fitzgerald, who co-authored several papers."""
    if not name:
        return False
    n = name.lower().replace(".", " ").replace(",", " ")
    toks = n.split()
    if "fitzgerald" not in toks:
        return False
    others = [t for t in toks if t != "fitzgerald"]
    return bool(others) and others[0].startswith("d") and not any(t.startswith("kate") for t in others) \
        and others not in (["kd"], ["k", "d"])


def fetch_coauthors(works: dict) -> dict:
    """Profiles + top collaborators for every OpenAlex author on the papers."""
    daniel_ids, coauthor_ids = set(), set()
    for w in works.values():
        for a in w["authorships"]:
            aid = a["author"]["id"]
            if not aid:
                continue
            if is_daniel(a["raw_author_name"]) or is_daniel(a["author"]["name"]):
                daniel_ids.add(aid)
            else:
                coauthor_ids.add(aid)
    coauthor_ids -= daniel_ids
    print(f"  Daniel's OpenAlex IDs: {sorted(daniel_ids)}; {len(coauthor_ids)} co-author IDs")

    profiles = fetch_author_profiles(sorted(daniel_ids | coauthor_ids))

    collaborators = {}
    for i, aid in enumerate(sorted(daniel_ids | coauthor_ids), 1):
        data = http(f"{OPENALEX}/works?filter=authorships.author.id:{aid}&group_by=authorships.author.id")
        collaborators[aid] = [{"id": short_id(g["key"]), "name": g["key_display_name"], "count": g["count"]}
                              for g in data.get("group_by", []) if short_id(g["key"]) != aid]
        if i % 20 == 0:
            print(f"  collaborators fetched for {i} authors")

    # Rank second-degree candidates (collaborators of co-authors who are not
    # themselves co-authors) and fetch their profiles too.
    first = daniel_ids | coauthor_ids
    score: dict[str, list] = {}
    for aid in coauthor_ids:
        for c in collaborators.get(aid, []):
            if c["id"] in first:
                continue
            s = score.setdefault(c["id"], [0, 0])
            s[0] += 1
            s[1] += c["count"]
    ranked = sorted(score, key=lambda k: (-score[k][0], -score[k][1]))[:400]
    second_profiles = fetch_author_profiles(ranked)

    return {"daniel_ids": sorted(daniel_ids), "coauthor_ids": sorted(coauthor_ids),
            "profiles": profiles, "second_degree_profiles": second_profiles,
            "collaborators": collaborators}


def fetch_author_profiles(ids: list[str]) -> dict:
    out = {}
    for start in range(0, len(ids), 50):
        chunk = ids[start:start + 50]
        data = http(f"{OPENALEX}/authors?filter=openalex:{'|'.join(chunk)}&per_page=50")
        for a in data["results"]:
            lki = a.get("last_known_institutions") or []
            out[short_id(a["id"])] = {
                "name": a.get("display_name"),
                "orcid": a.get("orcid"),
                "works_count": a.get("works_count"),
                "cited_by_count": a.get("cited_by_count"),
                "h_index": (a.get("summary_stats") or {}).get("h_index"),
                "i10_index": (a.get("summary_stats") or {}).get("i10_index"),
                "institution": ({"id": short_id(lki[0].get("id")), "name": lki[0].get("display_name"),
                                 "country": lki[0].get("country_code")} if lki else None),
                "topics": [t.get("display_name") for t in (a.get("topics") or [])[:3]],
            }
    print(f"  fetched {len(out)} author profiles")
    return out


def fetch_institutions(ids: list[str]) -> dict:
    out = {}
    for start in range(0, len(ids), 50):
        chunk = ids[start:start + 50]
        data = http(f"{OPENALEX}/institutions?filter=openalex:{'|'.join(chunk)}&per_page=50")
        for inst in data["results"]:
            geo = inst.get("geo") or {}
            out[short_id(inst["id"])] = {
                "name": inst.get("display_name"), "type": inst.get("type"), "ror": inst.get("ror"),
                "country": inst.get("country_code"), "city": geo.get("city"), "region": geo.get("region"),
                "lat": geo.get("latitude"), "lon": geo.get("longitude"),
            }
    print(f"  fetched {len(out)} institutions")
    return out


# ----------------------------------------------------------------------- PubMed
def fetch_pubmed(pmids: list[str]) -> dict:
    xml = http(f"{EUTILS}/efetch.fcgi?db=pubmed&retmode=xml&id={','.join(pmids)}", as_text=True)
    root = ET.fromstring(xml)
    out = {}
    for art in root.findall("PubmedArticle"):
        mc = art.find("MedlineCitation")
        pmid = mc.findtext("PMID")
        a = mc.find("Article")
        j = a.find("Journal")
        abstract = []
        for t in a.findall("Abstract/AbstractText"):
            abstract.append({"label": t.get("Label"), "text": _text(t)})
        authors = []
        for au in a.findall("AuthorList/Author"):
            if au.find("CollectiveName") is not None:
                authors.append({"collective": _text(au.find("CollectiveName"))})
                continue
            authors.append({
                "last": au.findtext("LastName"), "fore": au.findtext("ForeName"),
                "initials": au.findtext("Initials"),
                "orcid": next((i.text for i in au.findall("Identifier") if i.get("Source") == "ORCID"), None),
                "affiliations": [_text(x) for x in au.findall("AffiliationInfo/Affiliation")],
            })
        mesh = []
        for mh in mc.findall("MeshHeadingList/MeshHeading"):
            d = mh.find("DescriptorName")
            mesh.append({"term": d.text, "ui": d.get("UI"), "major": d.get("MajorTopicYN") == "Y" or any(
                q.get("MajorTopicYN") == "Y" for q in mh.findall("QualifierName")),
                "qualifiers": [q.text for q in mh.findall("QualifierName")]})
        ids = {i.get("IdType"): i.text for i in art.findall("PubmedData/ArticleIdList/ArticleId")}
        pd = j.find("JournalIssue/PubDate")
        out[pmid] = {
            "pmid": pmid,
            "title": _text(a.find("ArticleTitle")),
            "journal": j.findtext("Title"),
            "journal_iso": j.findtext("ISOAbbreviation"),
            "volume": j.findtext("JournalIssue/Volume"),
            "issue": j.findtext("JournalIssue/Issue"),
            "pages": a.findtext("Pagination/MedlinePgn"),
            "pub_year": pd.findtext("Year") or (pd.findtext("MedlineDate") or "")[:4],
            "pub_month": pd.findtext("Month"),
            "abstract": abstract,
            "authors": authors,
            "mesh": mesh,
            "keywords": [_text(k) for k in mc.findall("KeywordList/Keyword")],
            "publication_types": [p.text for p in a.findall("PublicationTypeList/PublicationType")],
            "grants": [{"id": g.findtext("GrantID"), "agency": g.findtext("Agency")}
                       for g in a.findall("GrantList/Grant")],
            "ids": {k: v for k, v in ids.items() if k in ("pubmed", "doi", "pmc", "pii", "mid")},
        }
    print(f"  PubMed: {len(out)} records")
    return out


def _text(el) -> str:
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip() if el is not None else ""


# ------------------------------------------------------------------- Europe PMC
def fetch_europepmc(dois: list[str]) -> dict:
    out = {}
    for doi in dois:
        q = requests.utils.quote(f'DOI:"{doi}"')
        res = http(f"{EPMC}/search?query={q}&format=json&resultType=core")["resultList"]["result"]
        if not res:
            print(f"  ! Europe PMC: no record for {doi}")
            continue
        r = res[0]
        rec = {"pmid": r.get("pmid"), "pmcid": r.get("pmcid"), "cited_by": r.get("citedByCount", 0),
               "is_open_access": r.get("isOpenAccess") == "Y", "in_epmc": r.get("inEPMC") == "Y",
               "citations": []}
        if r.get("pmid") and rec["cited_by"]:
            page = 1
            while True:
                d = http(f"{EPMC}/MED/{r['pmid']}/citations?format=json&pageSize=1000&page={page}")
                cl = (d.get("citationList") or {}).get("citation") or []
                rec["citations"] += [[c.get("pubYear"), c.get("journalAbbreviation")] for c in cl]
                if len(cl) < 1000:
                    break
                page += 1
        out[doi] = rec
        print(f"  Europe PMC {doi}: {rec['cited_by']} cites, {len(rec['citations'])} citing records")
    return out


# ------------------------------------------------------------- Semantic Scholar
def fetch_semanticscholar(dois: list[str]) -> dict:
    data = http(f"{S2}/paper/batch?fields=citationCount,influentialCitationCount,tldr,url,externalIds",
                method="POST", json_body={"ids": [f"DOI:{d}" for d in dois]})
    out = {}
    for doi, p in zip(dois, data):
        if not p:
            continue
        out[doi] = {"paper_id": p.get("paperId"), "url": p.get("url"),
                    "citations": p.get("citationCount"), "influential": p.get("influentialCitationCount"),
                    "tldr": (p.get("tldr") or {}).get("text")}
    print(f"  Semantic Scholar: {len(out)} papers")
    return out


def main() -> None:
    seed = json.loads(SEED.read_text(encoding="utf-8"))["publications"]
    dois = [p["doi"] for p in seed]
    print(f"{len(dois)} publications in seed")

    print("OpenAlex works…")
    works = fetch_openalex_works(dois)
    dump("openalex_works.json", works)

    print("PubMed…")
    pmids = [w["ids"]["pmid"].rsplit("/", 1)[-1] for w in works.values() if w["ids"].get("pmid")]
    missing = [d for d, w in works.items() if not w["ids"].get("pmid")]
    for doi in missing:  # resolve via E-utilities search on the DOI
        r = http(f"{EUTILS}/esearch.fcgi?db=pubmed&retmode=json&term={requests.utils.quote(doi)}[doi]")
        pmids += r["esearchresult"]["idlist"][:1]
    pubmed = fetch_pubmed(sorted(set(pmids)))
    dump("pubmed.json", pubmed)

    print("Europe PMC…")
    dump("europepmc.json", fetch_europepmc(dois))

    print("Semantic Scholar…")
    dump("semanticscholar.json", fetch_semanticscholar(dois))

    print("Co-authors (OpenAlex)…")
    co = fetch_coauthors(works)
    dump("coauthors.json", co)

    print("Institutions…")
    inst_ids = {i["id"] for w in works.values() for a in w["authorships"] for i in a["institutions"] if i["id"]}
    inst_ids |= {p["institution"]["id"] for p in co["profiles"].values() if p.get("institution")}
    dump("institutions.json", fetch_institutions(sorted(inst_ids)))

    print("World outlines…")
    dump("world-110m.json", http(WORLD_ATLAS))

    stamp = {"fetched": time.strftime("%Y-%m-%d"), "sources": {
        "PubMed": EUTILS, "OpenAlex": OPENALEX, "Europe PMC": EPMC, "Semantic Scholar": S2,
        "Natural Earth via world-atlas": WORLD_ATLAS}}
    dump("_meta.json", stamp)


if __name__ == "__main__":
    main()
