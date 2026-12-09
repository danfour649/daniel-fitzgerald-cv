#!/usr/bin/env python3
"""Build the static site from data/.

Inputs   data/publications.seed.json, data/cv.json, data/raw/*.json
Outputs  index.html                      prerendered page (works without JS)
         assets/data/profile.js          data for the interactive layer
         files/exports/*.bib|.ris|.json  citation exports

Usage:   python3 scripts/build.py
No third-party packages are needed.
"""
from __future__ import annotations

import collections
import datetime as dt
import html
import json
import math
import pathlib
import re
import shutil
import statistics
import unicodedata

import render  # sibling module: page templates

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"


def load(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


SEED = load(DATA / "publications.seed.json")["publications"]
CV = load(DATA / "cv.json")
OA = load(RAW / "openalex_works.json")
PM = load(RAW / "pubmed.json")
EPMC = load(RAW / "europepmc.json")
S2 = load(RAW / "semanticscholar.json")
CO = load(RAW / "coauthors.json")
INST = load(RAW / "institutions.json")
WORLD = load(RAW / "world-110m.json")
META = load(RAW / "_meta.json")
DANIEL = CV["profile"]["openalex"]
THIS_YEAR = int(META["fetched"][:4])

# Career chapters used for colour across every chart. Three groups, because the
# categorical palette is only colour-blind-safe for three classes in scatter-like
# views (the network); Wayne State and UChicago were one continuous lab era.
CHAPTERS = [
    {"id": "uic", "label": "University of Illinois at Chicago", "short": "UIC", "slot": 1},
    {"id": "radboud", "label": "Radboud University Nijmegen", "short": "Radboud", "slot": 2},
    {"id": "early", "label": "Wayne State University & University of Chicago", "short": "Wayne State & UChicago", "slot": 3},
]


# --------------------------------------------------------------------- helpers
def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def ascii_fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def name_key(last: str, fore: str | None) -> str:
    last = re.sub(r"[^a-z]", "", ascii_fold(last).lower())
    return f"{last}_{(fore or '?').strip()[:1].lower()}"


def pretty_fore(fore: str) -> str:
    """'K Luan' -> 'K. Luan';  'Constance Th W M' -> 'Constance Th. W. M.'"""
    out = []
    for tok in fore.split():
        if len(tok) == 1 or tok in ("Th",):
            out.append(tok + ".")
        else:
            out.append(tok)
    return " ".join(out)


def page_range(first: str | None, last: str | None, medline: str | None) -> str | None:
    if first and last and first != last:
        return f"{first}–{last}"
    if first:
        return first
    if medline:  # '210-9' -> '210–219'
        m = re.fullmatch(r"(\w*?)(\d+)-(\d+)", medline)
        if m:
            pre, a, b = m.groups()
            b = a[: len(a) - len(b)] + b if len(b) < len(a) else b
            return f"{pre}{a}–{pre}{b}"
        return medline
    return None


def sentence_title(t: str) -> str:
    return t.rstrip(".").strip()


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", ascii_fold(s).lower()).strip("-")


def h_index(counts) -> int:
    c = sorted(counts, reverse=True)
    return sum(1 for i, v in enumerate(c, 1) if v >= i)


def g_index(counts) -> int:
    c = sorted(counts, reverse=True)
    total, g = 0, 0
    for i, v in enumerate(c, 1):
        total += v
        if total >= i * i:
            g = i
    return g


# ------------------------------------------------------------------- taxonomy
# Tags are matched on title + MeSH + author keywords ("strong" evidence) or on
# >= 2 mentions in the abstract. Rules are deliberately transparent.
TAXONOMY = {
    "region": {
        "Amygdala": r"amygdal",
        "Prefrontal cortex": r"prefrontal|frontal (?:cortex|lobe|gyrus)|(?-i:\b[dv]?[lm]?PFC\b)|fronto-?limbic|amygdala-frontal",
        "Orbitofrontal cortex": r"orbitofrontal|(?-i:\bOFC\b)",
        "Anterior cingulate": r"anterior cingulate|gyrus cinguli|(?-i:\bd?ACC\b)|cingulate cortex",
        "Insula": r"\binsula|insular cortex",
        "Striatum": r"striat|caudate|nucleus accumbens|putamen|basal ganglia",
        "Hippocampus": r"hippocamp",
        "Thalamus": r"thalam",
        "Default mode network": r"default mode|posterior cingulate|precuneus",
    },
    "condition": {
        "Social anxiety disorder": r"social anxiety|social phobia|(?-i:\bg?SAD\b)|phobia, social",
        "Depression": r"depress|(?-i:\bMDD\b)",
        "PTSD & trauma": r"post-?traumatic|(?-i:\bPTSD\b)|combat trauma",
        "Children & adolescents": r"pediatric|paediatric|childhood|children|adolescen",
        "Impulsive aggression": r"aggress|intermittent explosive",
        "Substance use": r"heavy[- ]drinking|drinkers|crack cocaine|alcoholism|binge",
        "Panic disorder": r"panic disorder",
        "HIV": r"(?-i:\bHIV\b)",
    },
    "method": {
        "Functional MRI": r"functional magnetic resonance|functional MRI|scanned while|(?-i:\bfMRI\b)|(?-i:\bBOLD\b)|blood[- ]oxygen",
        "Functional connectivity": r"functional connectivity|(?<!structural )connectivity (?:at rest|during|to|predicts)",
        "Resting state": r"resting[- ]state|at rest\b",
        "Real-time fMRI": r"real-time",
        "MR spectroscopy": r"spectroscopy|(?-i:\b1?H?-?MRS\b)",
        "Structural MRI": r"diffusion tensor|(?-i:\bDTI\b)|morphometr|voxel-based|gr[ae]y matter|microstructure|neurostructural",
        "EEG / ERP": r"(?-i:\bP600\b|\bN400\b|\bERP\b|\bEEG\b)|event-related potential|electroenceph",
        "Psychophysiology": r"skin conductance|fear conditioning|fear learning|startle",
        "Pharmaco-imaging": r"placebo|double-blind|pharmaco-?fmri|oxytocin|oxycodone|cannabinoid|tetrahydrocannabinol|dronabinol|opioid modulation",
        "Treatment prediction": r"cognitive[- ]behaviou?ral therapy|(?-i:\bCBT\b|\bSSRI\b)|treatment",
        "Genetics": r"serotonin transporter gene|genotyp",
    },
    "construct": {
        "Emotion regulation": r"emotion regulat|regulatory brain|reappraisal|suppression of negative|regulation of negative",
        "Facial affect": r"\bfaces?\b|facial",
        "Fear & threat": r"\bfear|threat|aversive|harsh",
        "Memory": r"memory|autobiographical recall",
        "Reward & social decisions": r"reward|trust|reputation|decision",
        "Deception": r"decepti|\blies\b|\blying\b|lie detection",
        "Attention": r"attentional|perceptual load|attention bias",
        "Language": r"syntactic|semantic|(?-i:\bP600\b)",
        "Mood induction": r"mood induction|induced mood|self-induced|internally-generated|how mood|influence of mood",
    },
}
# Abstract mentions needed when a tag is not in the title, MeSH or keywords.
ABSTRACT_MIN = {"region": 2, "condition": 3, "method": 2, "construct": 2}
RULE_MIN = {"Functional MRI": 1, "Pharmaco-imaging": 1}  # one abstract mention is decisive
CHECK_TAGS = {"Humans", "Adult", "Male", "Female", "Young Adult", "Adolescent", "Middle Aged", "Child",
              "Aged", "Animals", "Healthy Volunteers"}


def tag_paper(title: str, abstract: str, mesh: list[str], keywords: list[str]) -> dict:
    strong = " | ".join([title] + mesh + keywords)
    tags = {}
    for dim, rules in TAXONOMY.items():
        hits = []
        for label, rx in rules.items():
            r = re.compile(rx, re.I)
            if r.search(strong) or len(r.findall(abstract)) >= RULE_MIN.get(label, ABSTRACT_MIN[dim]):
                hits.append(label)
        tags[dim] = hits
    return tags


# ------------------------------------------------------------- publications
def build_pubs():
    pm_by_doi = {v["ids"].get("doi", "").lower(): v for v in PM.values()}
    pubs = []
    for s in SEED:
        doi = s["doi"]
        w, p, e, s2 = OA[doi], pm_by_doi[doi], EPMC.get(doi, {}), S2.get(doi, {})
        me = next(i for i, a in enumerate(w["authorships"]) if a["author"]["id"] == DANIEL)
        authors = []
        for i, (a, oa) in enumerate(zip(p["authors"], w["authorships"])):
            if "collective" in a:
                authors.append({"n": a["collective"]})
                continue
            entry = {"n": f"{a['last']} {a['initials'] or ''}".strip(), "last": a["last"],
                     "fore": a.get("fore") or a.get("initials") or ""}
            if i == me:
                entry["me"] = True
            else:
                entry["k"] = name_key(a["last"], a.get("fore") or a.get("initials"))
                entry["oa"] = oa["author"]["id"]
            authors.append(entry)
        n = len(authors)
        role = "first" if me == 0 else ("last" if me == n - 1 else "middle")

        insts = [i["name"] for i in w["authorships"][me]["institutions"]]
        joined = " ".join(insts)
        if re.search(r"Illinois Chicago|Jesse Brown|Veterans Affairs", joined):
            chapter = "uic"
        elif re.search(r"Radboud|Donders", joined):
            chapter = "radboud"
        else:
            chapter = "early"
        home = next((i for i in insts if not i.startswith("Donders") and "Veterans" not in i), insts[0] if insts else None)

        abstract = p["abstract"]
        abstract_text = " ".join(a["text"] for a in abstract)
        mesh_all = [m["term"] for m in p["mesh"] if m["term"] not in CHECK_TAGS]
        tags = tag_paper(p["title"], abstract_text, mesh_all, p["keywords"])

        year = int(p["pub_year"])
        if year != s["year"]:
            print(f"  note: {doi} PubMed year {year} vs seed {s['year']} — using seed")
            year = s["year"]

        by_year = collections.Counter(int(y) for y, _ in e.get("citations", []) if y)
        b = w.get("biblio") or {}
        pct = w.get("citation_normalized_percentile") or {}
        oa_info = w.get("open_access") or {}
        pmcid = e.get("pmcid") or p["ids"].get("pmc")
        pubs.append({
            "id": p["pmid"],
            "pmid": p["pmid"],
            "pmcid": pmcid,
            "doi": doi,
            "openalex": w["id"],
            "s2": s2.get("paper_id"),
            "title": sentence_title(p["title"]),
            "year": year,
            "date": w.get("publication_date"),
            "journal": w.get("source") or p["journal"],
            "journal_iso": p["journal_iso"],
            "volume": p["volume"] or b.get("volume"),
            "issue": p["issue"] or b.get("issue"),
            "pages": page_range(b.get("first_page"), b.get("last_page"), p["pages"]),
            "pages_medline": p["pages"],
            "authors": authors,
            "me": me,
            "role": role,
            "chapter": chapter,
            "institution": home,
            "abstract": abstract,
            "tldr": s2.get("tldr"),
            "mesh": [{"t": m["term"], "major": m["major"]} for m in p["mesh"] if m["term"] not in CHECK_TAGS],
            "keywords": p["keywords"],
            "tags": tags,
            "pubtypes": [t for t in p["publication_types"] if t in (
                "Randomized Controlled Trial", "Clinical Trial", "Controlled Clinical Trial", "Comparative Study")],
            "grants": sorted({g["agency"] for g in p["grants"] if g["agency"]}),
            "cites": {"epmc": e.get("cited_by", 0), "openalex": w.get("cited_by_count") or 0,
                      "s2": s2.get("citations") or 0, "s2_influential": s2.get("influential") or 0},
            "by_year": {str(y): by_year[y] for y in sorted(by_year)},
            "fwci": round(w["fwci"], 2) if w.get("fwci") is not None else None,
            "percentile": round(pct["value"] * 100, 1) if pct.get("value") is not None else None,
            "top1": bool(pct.get("is_in_top_1_percent")),
            "top10": bool(pct.get("is_in_top_10_percent")),
            "oa": {"is_oa": bool(oa_info.get("is_oa")), "status": oa_info.get("oa_status"),
                   "url": oa_info.get("oa_url")},
            "pdf": s["pdf"],
            "topic": (w.get("primary_topic") or {}).get("name"),
            "subfield": (w.get("primary_topic") or {}).get("subfield"),
            "refs": w.get("referenced_works_count"),
        })
    for p in pubs:
        p["key"] = bibkey(p)
        p["cite"] = {"apa": cite_apa(p), "vancouver": cite_vancouver(p), "bibtex": bib_entry(p),
                     "ris": ris_entry(p, with_abstract=False)}
    return pubs


def cite_apa(p) -> str:
    names = []
    for a in p["authors"]:
        if "last" not in a:
            names.append(a["n"])
            continue
        inits = " ".join(f"{c}." for c in re.sub(r"[^A-Z]", "", a["n"].split(" ")[-1]))
        names.append(f"{a['last']}, {inits}")
    if len(names) > 20:
        names = names[:19] + ["…", names[-1]]
    auth = names[0] if len(names) == 1 else ", ".join(names[:-1]) + ", & " + names[-1]
    vol = p["volume"] or ""
    iss = f"({p['issue']})" if p["issue"] else ""
    pages = f", {p['pages']}" if p["pages"] else ""
    return f"{auth} ({p['year']}). {p['title']}. {p['journal']}, {vol}{iss}{pages}. https://doi.org/{p['doi']}"


def cite_vancouver(p) -> str:
    names = [a["n"] for a in p["authors"]]
    if len(names) > 6:
        names = names[:6] + ["et al"]
    vol = p["volume"] or ""
    iss = f"({p['issue']})" if p["issue"] else ""
    pages = f":{p['pages_medline']}" if p["pages_medline"] else ""
    return (f"{', '.join(names)}. {p['title']}. {p['journal_iso']}. {p['year']};{vol}{iss}{pages}. "
            f"doi:{p['doi']}. PMID: {p['pmid']}.")


def bibkey(p) -> str:
    first = ascii_fold(p["authors"][0].get("last", "anon")).replace(" ", "")
    word = next((w for w in re.findall(r"[A-Za-z]+", p["title"]) if len(w) > 3), "paper").lower()
    return f"{first}{p['year']}{word}"


# ---------------------------------------------------------------- co-authors
def build_coauthors(pubs):
    people: dict[str, dict] = {}
    for p in pubs:
        for a in p["authors"]:
            k = a.get("k")
            if not k:
                continue
            person = people.setdefault(k, {"k": k, "fores": [], "last": a["last"], "oa": set(), "papers": [],
                                           "chapters": collections.Counter(), "first_author": 0, "last_author": 0})
            person["fores"].append(a["fore"])
            if a.get("oa"):
                person["oa"].add(a["oa"])
            person["papers"].append(p["id"])
            person["chapters"][p["chapter"]] += 1
    year_of = {p["id"]: p["year"] for p in pubs}
    out = []
    for k, person in people.items():
        fore = max(person["fores"], key=lambda f: (len(f.split()), len(f)))
        oa_id = sorted(person["oa"])[0] if person["oa"] else None
        prof = CO["profiles"].get(oa_id, {}) if oa_id else {}
        years = sorted(year_of[i] for i in person["papers"])
        initials = re.sub(r"[^A-Z]", "", "".join(t[0] for t in fore.split() if t))
        out.append({
            "k": k,
            "name": f"{pretty_fore(fore)} {person['last']}",
            "short": f"{person['last']} {initials}",
            "oa": oa_id,
            "orcid": (prof.get("orcid") or "").replace("https://orcid.org/", "") or None,
            "inst": (prof.get("institution") or {}).get("name"),
            "country": (prof.get("institution") or {}).get("country"),
            "works": prof.get("works_count"),
            "cited": prof.get("cited_by_count"),
            "h": prof.get("h_index"),
            "topics": prof.get("topics", []),
            "papers": person["papers"],
            "n": len(person["papers"]),
            "years": [years[0], years[-1]],
            "chapter": person["chapters"].most_common(1)[0][0],
        })
    out.sort(key=lambda c: (-c["n"], c["name"]))
    return out


def build_edges(pubs):
    w = collections.Counter()
    for p in pubs:
        ks = sorted({a["k"] for a in p["authors"] if a.get("k")})
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                w[(ks[i], ks[j])] += 1
    return [[a, b, n] for (a, b), n in sorted(w.items())]


def build_second_degree(coauthors, limit=60):
    first_ids = {c["oa"] for c in coauthors if c["oa"]} | {DANIEL}
    key_of_oa = {c["oa"]: c["k"] for c in coauthors if c["oa"]}
    first_keys = {c["k"] for c in coauthors} | {"fitzgerald_d"}
    profiles = {**CO.get("second_degree_profiles", {}), **CO["profiles"]}

    def key_from_display(name: str) -> str | None:
        toks = re.sub(r"[^a-z ]", " ", ascii_fold(name).lower()).split()
        return f"{toks[-1]}_{toks[0][0]}" if toks else None

    agg: dict[str, dict] = {}
    reach = set()
    for oa_id, ck in key_of_oa.items():
        for c in CO["collaborators"].get(oa_id, []):
            if c["id"] in first_ids:
                continue
            nk = key_from_display(c["name"])
            if not nk or nk in first_keys:
                continue  # same person as a co-author under a split OpenAlex ID
            reach.add(nk)
            a = agg.setdefault(nk, {"ids": set(), "name": c["name"], "via": collections.Counter()})
            a["ids"].add(c["id"])
            a["via"][ck] += c["count"]
    ranked = sorted(agg.items(), key=lambda kv: (-len(kv[1]["via"]), -sum(kv[1]["via"].values()), kv[0]))
    out = []
    for nk, a in ranked[:limit]:
        pid = max(a["ids"], key=lambda i: (profiles.get(i, {}).get("works_count") or 0))
        prof = profiles.get(pid, {})
        out.append({
            "k": "2:" + nk,
            "name": prof.get("name") or a["name"],
            "oa": pid,
            "inst": (prof.get("institution") or {}).get("name"),
            "country": (prof.get("institution") or {}).get("country"),
            "works": prof.get("works_count"),
            "h": prof.get("h_index"),
            "via": [[k, n] for k, n in a["via"].most_common()],
        })
    return out, len(reach)


# ------------------------------------------------------------- geography
def equal_earth(lon: float, lat: float) -> tuple[float, float]:
    a1, a2, a3, a4 = 1.340264, -0.081106, 0.000893, 0.003796
    m = math.sqrt(3) / 2
    lam, phi = math.radians(lon), math.radians(lat)
    th = math.asin(m * math.sin(phi))
    t2, t6 = th * th, th ** 6
    x = lam * math.cos(th) / (m * (a1 + 3 * a2 * t2 + t6 * (7 * a3 + 9 * a4 * t2)))
    y = th * (a1 + a2 * t2 + t6 * (a3 + a4 * t2))
    return x, y


MAP_W, MAP_H = 1000.0, 486.0
_EE_XMAX = equal_earth(180, 0)[0]
_EE_YMAX = equal_earth(0, 90)[1]


def project(lon, lat):
    x, y = equal_earth(lon, lat)
    return (round((x / _EE_XMAX + 1) * MAP_W / 2, 1), round((1 - y / _EE_YMAX) * MAP_H / 2, 1))


ISO_NUM = {"US": "840", "NL": "528", "AU": "036", "DE": "276", "GB": "826", "CA": "124", "ZA": "710",
           "CH": "756", "FR": "250", "IT": "380", "ES": "724", "SE": "752", "BE": "056", "CN": "156",
           "JP": "392", "IL": "376", "IN": "356", "BR": "076", "NO": "578", "DK": "208", "IE": "372"}


def build_world(active_countries: set[str]):
    topo = WORLD
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)

    def ring(indices):
        pts = []
        for i in indices:
            seg = arcs[i] if i >= 0 else arcs[~i][::-1]
            pts.extend(seg if not pts else seg[1:])
        return pts

    active_num = {ISO_NUM[c] for c in active_countries if c in ISO_NUM}
    out = []
    for geom in topo["objects"]["countries"]["geometries"]:
        if geom.get("id") == "010":  # Antarctica
            continue
        polys = geom["arcs"] if geom["type"] == "MultiPolygon" else [geom["arcs"]] if geom["type"] == "Polygon" else []
        d = []
        for poly in polys:
            for r in poly:
                pts = [project(lon, lat) for lon, lat in ring(r)]
                # Integer pixels on a 1000-wide map, relative moves, duplicates dropped.
                ipts = []
                for x, y in pts:
                    q = (round(x), round(y))
                    if not ipts or q != ipts[-1]:
                        ipts.append(q)
                if len(ipts) < 3:
                    continue
                rel = [f"{b[0] - a[0]},{b[1] - a[1]}" for a, b in zip(ipts, ipts[1:])]
                d.append(f"M{ipts[0][0]},{ipts[0][1]}l" + " ".join(rel).replace(" -", "-") + "z")
        if d:
            out.append({"id": geom.get("id"), "name": geom.get("properties", {}).get("name"),
                        "on": geom.get("id") in active_num, "d": "".join(d)})
    return out


def build_places(pubs):
    by_doi = {p["doi"]: p for p in pubs}
    cities: dict[tuple, dict] = {}
    countries = set()
    for doi, w in OA.items():
        p = by_doi[doi]
        for a in w["authorships"]:
            for i in a["institutions"]:
                info = INST.get(i["id"])
                if not info or info.get("lat") is None:
                    continue
                countries.add(info["country"])
                key = (info.get("city"), info["country"])
                c = cities.setdefault(key, {"city": info.get("city"), "country": info["country"], "lat": [], "lon": [],
                                            "insts": collections.Counter(), "papers": set(), "people": set()})
                c["lat"].append(info["lat"])
                c["lon"].append(info["lon"])
                c["insts"][info["name"]] += 1
                c["papers"].add(p["id"])
                if a["author"]["id"] and a["author"]["id"] != DANIEL:
                    c["people"].add(a["author"]["id"])
    out = []
    for c in cities.values():
        lat, lon = statistics.mean(c["lat"]), statistics.mean(c["lon"])
        x, y = project(lon, lat)
        out.append({"city": c["city"], "country": c["country"], "x": x, "y": y, "lat": round(lat, 3),
                    "lon": round(lon, 3), "insts": [n for n, _ in c["insts"].most_common()],
                    "papers": len(c["papers"]), "people": len(c["people"])})
    out.sort(key=lambda c: -c["papers"])
    n_insts = len({i["id"] for w in OA.values() for a in w["authorships"] for i in a["institutions"]})
    return out, sorted(countries), n_insts


def build_career():
    pts = []
    for pos in sorted(CV["positions"], key=lambda p: p["start"]):
        x, y = project(pos["lon"], pos["lat"])
        pts.append({"x": x, "y": y, "city": pos["city"], "org": pos["org"], "start": pos["start"][:4]})
    return pts


# --------------------------------------------------------------- metrics
def build_metrics(pubs, coauthors, n_second, places, countries, n_insts):
    def src(key):
        counts = [p["cites"][key] for p in pubs]
        h = h_index(counts)
        return {"citations": sum(counts), "h": h, "i10": sum(1 for c in counts if c >= 10), "g": g_index(counts),
                "max": max(counts)}

    years = [p["year"] for p in pubs]
    fwcis = [p["fwci"] for p in pubs if p["fwci"] is not None]
    by_year = collections.Counter()
    by_year_chapter = collections.defaultdict(collections.Counter)
    for p in pubs:
        for y, n in p["by_year"].items():
            by_year[int(y)] += n
            by_year_chapter[int(y)][p["chapter"]] += n
    citing_journals = collections.Counter(j for p in pubs for _, j in EPMC[p["doi"]]["citations"] if j)
    reported = CV["reported_metrics"][0]
    m = {
        "articles": len(pubs),
        "span": [min(years), max(years)],
        "roles": dict(collections.Counter(p["role"] for p in pubs)),
        "sources": {"epmc": src("epmc"), "openalex": src("openalex"), "s2": src("s2"),
                    "scholar": {"citations": reported["citations"], "h": reported["h_index"], "reported": True}},
        "fwci_mean": round(statistics.mean(fwcis), 2),
        "fwci_median": round(statistics.median(fwcis), 2),
        "fwci_above_1": sum(1 for f in fwcis if f >= 1),
        "fwci_n": len(fwcis),
        "top1": sum(p["top1"] for p in pubs),
        "top10": sum(p["top10"] for p in pubs),
        "coauthors": len(coauthors),
        "second_degree": n_second,
        "institutions": n_insts,
        "countries": len(countries),
        "cities": len(places),
        "journals": len({p["journal"] for p in pubs}),
        "pdfs": sum(1 for p in pubs if p["pdf"]),
        "open_access": sum(1 for p in pubs if p["oa"]["is_oa"]),
        "mean_authors": round(statistics.mean(len(p["authors"]) for p in pubs), 1),
        "influential": sum(p["cites"]["s2_influential"] for p in pubs),
        "citations_by_year": [{"year": y, **{c["id"]: by_year_chapter[y][c["id"]] for c in CHAPTERS},
                               "total": by_year[y]} for y in range(min(by_year), THIS_YEAR + 1)],
        "citing_records": sum(by_year.values()),
        "citing_journals": citing_journals.most_common(12),
        "citing_journals_n": len(citing_journals),
        "pubs_by_year": [{"year": y, **{c["id"]: sum(1 for p in pubs if p["year"] == y and p["chapter"] == c["id"])
                                        for c in CHAPTERS}} for y in range(min(years), max(years) + 1)],
        "partial_year": THIS_YEAR,
    }
    oa_years = collections.Counter()
    for w in OA.values():
        for c in w.get("counts_by_year") or []:
            oa_years[c["year"]] += c["cited_by_count"]
    m["oa_by_year"] = [{"year": y, "total": oa_years[y]} for y in range(min(oa_years), THIS_YEAR + 1)]
    m["m_quotient"] = round(m["sources"]["epmc"]["h"] / (THIS_YEAR - min(years) + 1), 2)
    for ch in CHAPTERS:
        ys = [p["year"] for p in pubs if p["chapter"] == ch["id"]]
        ch["years"] = f"{min(ys)}–{max(ys)}"
        ch["n"] = len(ys)
    return m


def build_tag_index(pubs):
    out = {}
    for dim in TAXONOMY:
        c = collections.Counter(t for p in pubs for t in p["tags"][dim])
        out[dim] = [{"label": t, "n": c[t], "years": sorted({p["year"] for p in pubs if t in p["tags"][dim]})}
                    for t in TAXONOMY[dim] if c[t]]
    return out


# --------------------------------------------------------------- exports
def latex_escape(s: str) -> str:
    return s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("–", "--").replace("#", r"\#")


def bib_entry(p) -> str:
    authors = " and ".join(f"{a['last']}, {pretty_fore(a['fore'])}" if "last" in a else a["n"] for a in p["authors"])
    fields = [("author", authors), ("title", "{" + p["title"] + "}"), ("journal", p["journal"]),
              ("year", str(p["year"])), ("volume", p["volume"]), ("number", p["issue"]),
              ("pages", (p["pages"] or "").replace("–", "--") or None), ("doi", p["doi"]),
              ("pmid", p["pmid"]), ("pmcid", p["pmcid"])]
    body = ",\n".join(f"  {k} = {{{latex_escape(v) if k != 'doi' else v}}}" for k, v in fields if v)
    return f"@article{{{p['key']},\n{body}\n}}\n"


def ris_entry(p, with_abstract=True) -> str:
    lines = ["TY  - JOUR"]
    lines += [f"AU  - {a['last']}, {pretty_fore(a['fore'])}" if "last" in a else f"AU  - {a['n']}" for a in p["authors"]]
    lines += [f"TI  - {p['title']}", f"JO  - {p['journal']}", f"J2  - {p['journal_iso']}", f"PY  - {p['year']}"]
    if p["volume"]:
        lines.append(f"VL  - {p['volume']}")
    if p["issue"]:
        lines.append(f"IS  - {p['issue']}")
    if p["pages"]:
        sp, _, ep = p["pages"].partition("–")
        lines.append(f"SP  - {sp}")
        if ep:
            lines.append(f"EP  - {ep}")
    lines += [f"DO  - {p['doi']}", f"AN  - PMID:{p['pmid']}", f"UR  - https://doi.org/{p['doi']}"]
    if with_abstract:
        for ab in p["abstract"]:
            lines.append(f"AB  - {(ab['label'] + ': ') if ab['label'] else ''}{ab['text']}")
    lines.append("ER  - ")
    return "\n".join(lines) + "\n"


def export_bibtex(pubs) -> str:
    head = f"% Publications of {CV['profile']['name']} — generated {META['fetched']} from PubMed/OpenAlex\n"
    return head + "\n" + "\n".join(bib_entry(p) for p in sorted(pubs, key=lambda p: (p["year"], p["key"])))


def export_ris(pubs) -> str:
    return "\n".join(ris_entry(p) for p in sorted(pubs, key=lambda p: (p["year"], p["key"])))


def export_csl(pubs) -> list:
    out = []
    for p in sorted(pubs, key=lambda p: (p["year"], p["key"])):
        item = {"id": p["key"], "type": "article-journal", "title": p["title"],
                "author": [{"family": a["last"], "given": pretty_fore(a["fore"])} if "last" in a else {"literal": a["n"]}
                           for a in p["authors"]],
                "container-title": p["journal"], "container-title-short": p["journal_iso"],
                "issued": {"date-parts": [[p["year"]]]}, "DOI": p["doi"], "PMID": p["pmid"]}
        if p["pmcid"]:
            item["PMCID"] = p["pmcid"]
        for k, v in (("volume", p["volume"]), ("issue", p["issue"]), ("page", p["pages"])):
            if v:
                item[k] = v
        out.append(item)
    return out


# ------------------------------------------------------------------ main
def assign_slugs(pubs) -> None:
    """papers/<year>-<title words>/ — readable, stable, and at most ~72 characters."""
    used = set()
    for p in pubs:
        out = str(p["year"])
        for w in render.slug(p["title"]).split("-"):
            if len(out) + 1 + len(w) > 72:
                break
            out += "-" + w
        if out in used:
            out += "-" + p["pmid"]
        used.add(out)
        p["slug"] = out


def sitemap_xml(site, pubs) -> str:
    when = META["fetched"]
    urls = [site] + [site + render.paper_path(p) for p in sorted(pubs, key=lambda p: (-p["year"], p["slug"]))]
    body = "".join(f"  <url><loc>{html.escape(u)}</loc><lastmod>{when}</lastmod></url>\n" for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}</urlset>\n'


def llms_txt(site, pubs, metrics) -> str:
    """A plain-text summary for AI assistants and answer engines (llmstxt.org)."""
    prof = CV["profile"]
    aka = prof.get("aka") or []
    sch = metrics["sources"]["scholar"]
    lines = [f"# {prof['name']}" + (f" ({aka[0]})" if aka else ""), "",
             f"> {prof['headline']}. Based in {prof['location']}. {metrics['articles']} peer-reviewed articles "
             f"({metrics['span'][0]}–{metrics['span'][1]}); {sch['citations']:,} citations and h-index {sch['h']} on Google Scholar.", "",
             f"Also known as: {', '.join(aka)}." if aka else "", "",
             f"- [Research profile and academic CV]({site}): interactive co-author network, citation analytics, full publication list",
             f"- [Academic CV (PDF)]({site}{CV['downloads'][0]['file']})",
             f"- [All publications (BibTeX)]({site}files/exports/fitzgerald-publications.bib)", "",
             "## Profiles", ""]
    lines += [f"- [{l['label']}]({l['url']})" + (f": {l['id']}" if l.get("id") else "") for l in CV["links"]]
    if CV.get("ventures"):
        lines += ["", "## Ventures", ""] + [f"- [{v['label']}]({v['url']})" for v in CV["ventures"]]
    lines += ["", "## Publications", ""]
    for p in sorted(pubs, key=lambda p: (-p["year"], p["slug"])):
        lines.append(f"- [{p['title']}]({site}{render.paper_path(p)}): {p['cite']['vancouver']}")
    return "\n".join(lines).replace("\n\n\n", "\n\n") + "\n"


def main():
    pubs = build_pubs()
    assign_slugs(pubs)
    coauthors = build_coauthors(pubs)
    edges = build_edges(pubs)
    second, n_second = build_second_degree(coauthors)
    places, countries, n_insts = build_places(pubs)
    metrics = build_metrics(pubs, coauthors, n_second, places, countries, n_insts)
    tags = build_tag_index(pubs)
    world = build_world(set(countries))
    career = build_career()

    profile = {
        "generated": META["fetched"],
        "profile": CV["profile"],
        "chapters": CHAPTERS,
        "metrics": metrics,
        "tags": tags,
        "pubs": [{**{k: v for k, v in p.items() if k not in ("abstract", "keywords", "pages_medline", "refs")},
                  "authors": [{k: v for k, v in a.items() if k in ("n", "k", "me")} for a in p["authors"]]}
                 for p in pubs],
        "coauthors": coauthors,
        "edges": edges,
        "second": second,
        "places": places,
        "career_path": career,
        "world": world,
        "map": {"w": MAP_W, "h": MAP_H},
        "positions": CV["positions"],
        "education": CV["education"],
        "conferences": CV["conferences"],
    }
    (ROOT / "assets" / "data").mkdir(parents=True, exist_ok=True)
    js = "/* Generated by scripts/build.py — do not edit by hand. */\nwindow.PROFILE = " + \
         json.dumps(profile, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (ROOT / "assets" / "data" / "profile.js").write_text(js, encoding="utf-8")

    exports = ROOT / "files" / "exports"
    exports.mkdir(parents=True, exist_ok=True)
    (exports / "fitzgerald-publications.bib").write_text(export_bibtex(pubs), encoding="utf-8")
    (exports / "fitzgerald-publications.ris").write_text(export_ris(pubs), encoding="utf-8")
    (exports / "fitzgerald-publications.csl.json").write_text(
        json.dumps(export_csl(pubs), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    page = render.render_page(pubs=pubs, coauthors=coauthors, second=second, metrics=metrics, tags=tags,
                              places=places, countries=countries, cv=CV, chapters=CHAPTERS, meta=META)
    (ROOT / "index.html").write_text(page, encoding="utf-8")

    # one page per article (Google Scholar citation_* tags), plus the files crawlers look for
    shutil.rmtree(ROOT / "papers", ignore_errors=True)
    articles = render.paper_pages(pubs=pubs, cv=CV, chapters=CHAPTERS, coauthors=coauthors, meta=META)
    for rel, doc in articles.items():
        (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / rel).write_text(doc, encoding="utf-8")
    site = CV["profile"].get("site_url", "")
    if site:
        (ROOT / "sitemap.xml").write_text(sitemap_xml(site, pubs), encoding="utf-8")
        (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {site}sitemap.xml\n", encoding="utf-8")
        (ROOT / "llms.txt").write_text(llms_txt(site, pubs, metrics), encoding="utf-8")

    print(f"built: {len(pubs)} pubs, {len(coauthors)} co-authors, {len(edges)} co-author links, "
          f"{len(second)} second-degree shown of {n_second}, {len(places)} cities in {len(countries)} countries; "
          f"profile.js {len(js) / 1024:.0f} KB, index.html {len(page) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
