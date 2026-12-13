"""HTML renderer for scripts/build.py.

Everything a reader needs (profile, metrics, publications with abstracts,
career, presentations) is rendered here as static HTML so the page works
without JavaScript, prints cleanly and is indexable. The interactive layer in
assets/js/ enhances this markup; it never replaces content.
"""
from __future__ import annotations

import collections
import html
import json
import re

ASSET_VERSION = "1"


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def fmt(n) -> str:
    return f"{n:,}" if isinstance(n, int) else str(n)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


ICONS = {
    "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    "moon": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',
    "sun": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
    "pin": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>',
    "mail": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>',
    "download": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m0 0-4-4m4 4 4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/></svg>',
    "quote": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 7h4v4H7zM7 11c0 3-1 4-3 5M15 7h4v4h-4zM15 11c0 3-1 4-3 5"/></svg>',
    "file": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/></svg>',
    "unlock": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.5-2"/></svg>',
    "award": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="9" r="6"/><path d="m8.5 14-1.5 7 5-3 5 3-1.5-7"/></svg>',
    "link": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1"/><path d="M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/></svg>',
    "x": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    "plus": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
    "minus": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M5 12h14"/></svg>',
    "reset": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg>',
    "printer": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9V3h12v6M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="7"/></svg>',
}

ID_ICON = {  # small identity marks for profile links (text-only, no third-party assets)
    "orcid": ("#a6ce39", "iD"), "scholar": ("#4285f4", "G"), "wos": ("#5e33bf", "W"), "scopus": ("#e9711c", "S"),
    "openalex": ("#c13e3e", "OA"), "s2": ("#1857b6", "S2"), "researchgate": ("#00ccbb", "R"),
    "academia": ("#41454a", "A"), "researchcom": ("#2b6cb0", "R"), "github": ("#24292f", "GH"),
}


def id_icon(kind: str) -> str:
    color, text = ID_ICON.get(kind, ("#888", "•"))
    fs = "8px" if len(text) > 1 else "9.5px"
    return f'<span class="ico ico-{esc(kind)}" style="background:{color};font-size:{fs}" aria-hidden="true">{esc(text)}</span>'


# --------------------------------------------------------------------- head
FAVICON = ("data:image/svg+xml," + re.sub(r"\s+", " ", """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>
  <defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='%231757ac'/>
  <stop offset='.6' stop-color='%23338ced'/><stop offset='1' stop-color='%2300b894'/></linearGradient></defs>
  <rect width='64' height='64' rx='14' fill='url(%23g)'/><text x='32' y='42' font-family='Georgia,serif'
  font-size='26' font-weight='700' text-anchor='middle' fill='white'>DF</text></svg>""")).replace('"', "%22")
THEME_BOOT = """<script>
  (function () {
    var d = document.documentElement; d.classList.add('js');
    try { var t = localStorage.getItem('theme'); if (t === 'light' || t === 'dark') d.dataset.theme = t; } catch (e) {}
  })();
</script>"""


def paper_path(p) -> str:
    """Site-relative path of an article's own page (trailing slash: served as papers/<slug>/index.html)."""
    return f"papers/{p['slug']}/"


def names(p) -> tuple[str, str]:
    """('Daniel Fitzgerald', 'Dan Fitz'): the plain name people search for, and the first alias."""
    aka = p.get("aka") or []
    return f"{p['given']} {p['family']}", (aka[0] if aka else "")


def person_ld(cv, site) -> dict:
    p = cv["profile"]
    return {
        "@type": "Person", "@id": f"{site}#person", "name": p["name"], "alternateName": p.get("aka", []),
        "givenName": p["given"], "familyName": p["family"],
        "jobTitle": "Senior data engineer", "description": p["headline"], **({"url": site, "mainEntityOfPage": site} if site else {}),
        "address": {"@type": "PostalAddress", "addressLocality": "Fredericton", "addressRegion": "NB", "addressCountry": "CA"},
        "homeLocation": {"@type": "Place", "name": p["location"]},
        "identifier": {"@type": "PropertyValue", "propertyID": "ORCID", "value": p["orcid"]},
        "sameAs": [l["url"] for l in cv["links"]],
        "alumniOf": [{"@type": "CollegeOrUniversity", "name": n} for n in dict.fromkeys(e["org"] for e in cv["education"])],
        "knowsAbout": ["Affective neuroscience", "Functional MRI", "Social anxiety disorder", "Emotion regulation",
                       "Amygdala", "Data engineering"],
    }


def article_ld(pub, site, with_abstract=False) -> dict:
    d = {
        "@type": "ScholarlyArticle", "@id": f"https://doi.org/{pub['doi']}", "headline": pub["title"][:110],
        "name": pub["title"], "datePublished": pub.get("date") or str(pub["year"]),
        **({"url": site + paper_path(pub)} if site and pub.get("slug") else {}),
        "author": [{"@type": "Person", "name": a["n"]} if not a.get("me") else {"@id": f"{site}#person"}
                   for a in pub["authors"]],
        "isPartOf": {"@type": "Periodical", "name": pub["journal"]},
        "identifier": [{"@type": "PropertyValue", "propertyID": "DOI", "value": pub["doi"]},
                       {"@type": "PropertyValue", "propertyID": "PMID", "value": pub["pmid"]}],
        "sameAs": [f"https://doi.org/{pub['doi']}", f"https://pubmed.ncbi.nlm.nih.gov/{pub['pmid']}/"],
    }
    if with_abstract and pub.get("abstract"):
        d["abstract"] = " ".join(((a["label"].title() + ": ") if a["label"] else "") + a["text"] for a in pub["abstract"])
    if with_abstract and pub.get("mesh"):
        d["keywords"] = [m["t"] for m in pub["mesh"]]
    if pub.get("oa", {}).get("is_oa"):
        d["isAccessibleForFree"] = True
    return d


def json_ld(graph) -> str:
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False,
                      separators=(",", ":")).replace("</", "<\\/")


def head(cv, metrics, pubs, meta) -> str:
    p = cv["profile"]
    site = p.get("site_url", "")
    plain, nick = names(p)
    scholar = metrics["sources"]["scholar"]
    # lead with the names people search for (and the city), as mvtfredericton.ca does with its alias
    title = f"{plain} ({nick}) — Research CV · Fredericton, NB" if nick else f"{p['name']} — Research CV"
    desc = (f"{p['name']}{f' ({nick})' if nick else ''}, Fredericton, New Brunswick: affective neuroscience & fMRI "
            f"researcher ({metrics['articles']} articles, {fmt(scholar['citations'])} Google Scholar citations), "
            f"now a senior data engineer. Publications, co-author network and citation analytics.")
    canonical = (f'\n<meta property="og:url" content="{esc(site)}">\n<link rel="canonical" href="{esc(site)}">') if site else ""
    graph = [
        {"@type": "WebSite", "@id": f"{site}#website", "url": site, "name": plain,
         "alternateName": [x for x in (p["name"], nick) if x], "inLanguage": "en-CA", "publisher": {"@id": f"{site}#person"}},
        {"@type": "ProfilePage", "@id": f"{site}#profile-page", "url": site, "name": title, "inLanguage": "en-CA",
         "isPartOf": {"@id": f"{site}#website"}, "mainEntity": {"@id": f"{site}#person"},
         "dateModified": metrics.get("generated") or meta["fetched"]},
        person_ld(cv, site),
    ] + [article_ld(pub, site) for pub in pubs]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="{esc(p['name'])}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#f7f8fa" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0b0b0b" media="(prefers-color-scheme: dark)">
<meta property="og:type" content="profile">
<meta property="og:site_name" content="{esc(plain)}">
<meta property="og:locale" content="en_CA">
<meta property="og:title" content="{esc(p['name'])}{esc(f' ({nick})' if nick else '')} — Research profile">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{esc(site)}assets/img/og-card.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(p['name'])} — research profile summary card">{canonical}
<meta property="profile:first_name" content="{esc(p['given'])}">
<meta property="profile:last_name" content="{esc(p['family'])}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{FAVICON}">
<link rel="sitemap" type="application/xml" href="sitemap.xml">
<link rel="stylesheet" href="assets/css/site.css?v={ASSET_VERSION}">
{THEME_BOOT}
<script type="application/ld+json">{json_ld(graph)}</script>
<script defer src="/_vercel/insights/script.js"></script>
</head>"""


# ------------------------------------------------------------------- header
NAV = [("overview", "Overview"), ("impact", "Impact"), ("network", "Network"), ("places", "Geography"),
       ("research", "Themes"), ("publications", "Publications"), ("career", "Career"),
       ("presentations", "Presentations")]


def header(cv) -> str:
    nav = "".join(f'<a href="#{i}">{esc(l)}</a>' for i, l in NAV)
    return f"""<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header" id="top">
  <div class="wrap">
    <a class="brand" href="#overview" aria-label="{esc(cv['profile']['name'])} — top of page">
      <span class="monogram" aria-hidden="true">DF</span><span class="brand-name">{esc(cv['profile']['name'])}</span>
    </a>
    <nav class="nav" aria-label="Sections">{nav}</nav>
    <div class="header-actions">
      <button class="search-trigger js-only" type="button" id="open-palette" aria-label="Search publications, co-authors and sections" aria-keyshortcuts="Control+K Meta+K">
        {ICONS['search']}<span>Search profile</span><kbd>⌘K</kbd>
      </button>
      <button class="icon-btn js-only" type="button" id="theme-toggle" aria-label="Toggle dark mode">{ICONS['moon']}</button>
    </div>
  </div>
</header>
<main id="main">"""


# --------------------------------------------------------------------- hero
# Citation sources for the "At a glance" switcher, in button order; the first is the default.
def citation_sources(metrics) -> list[dict]:
    n = metrics["articles"]
    return [
        {"key": "scholar", "label": "Google Scholar", "name": "Google Scholar", "scope": "all indexed items",
         "note": f"As reported on the Google Scholar profile, which also counts items beyond these {n} journal articles. "
                 f"The other indexes count only these articles."},
        {"key": "openalex", "label": "OpenAlex", "name": "OpenAlex", "scope": f"across {n} articles",
         "note": "OpenAlex indexes journals, books, preprints and conference papers, so counts run higher than Europe PMC."},
        {"key": "s2", "label": "Semantic Scholar", "name": "Semantic Scholar", "scope": f"across {n} articles",
         "note": f"Semantic Scholar also flags “highly influential” citations: {fmt(metrics['influential'])} across these articles."},
        {"key": "epmc", "label": "Europe PMC", "name": "Europe PMC", "scope": f"across {n} articles",
         "note": "Europe PMC counts citations from PubMed-indexed literature — the most conservative of the four."},
    ]


def hero(cv, metrics, pubs, coauthors) -> str:
    p = cv["profile"]
    src = metrics["sources"]["epmc"]
    sources = citation_sources(metrics)
    default = sources[0]
    dsrc = metrics["sources"][default["key"]]
    seg = "".join(
        f'<button type="button" data-src="{s["key"]}" data-name="{esc(s["name"])}" data-scope="{esc(s["scope"])}" '
        f'data-note="{esc(s["note"])}" aria-pressed="{str(s is default).lower()}">{esc(s["label"])}</button>'
        for s in sources)
    h_sub = "Google Scholar profile" if default["key"] == "scholar" else f"m-quotient {metrics['m_quotient']}"
    top = max(pubs, key=lambda x: x["cites"]["epmc"])
    phan = next((c for c in coauthors if c["k"] == "phan_k"), None)
    top_rank = (" — in the top 1% of its field by normalised citations (OpenAlex)" if top["top1"] else
                " — in the top 10% of its field (OpenAlex)" if top["top10"] else "")
    bio = (
        f"{esc(p['name'])}{f' ({esc(names(p)[1])})' if names(p)[1] else ''} spent fifteen years in human affective neuroscience, running and analysing functional MRI, "
        f"MR spectroscopy, EEG and psychophysiology studies of how the brain generates and regulates emotion, and how "
        f"those circuits differ in social anxiety, depression, PTSD and impulsive aggression. He worked at Wayne State "
        f"University, the University of Chicago, Radboud University Nijmegen and the University of Illinois at Chicago"
        f"{', most of that time with K. Luan Phan (co-author on ' + str(phan['n']) + ' of the ' + str(metrics['articles']) + ' articles)' if phan else ''}. "
        f"His <strong>{metrics['articles']} peer-reviewed articles</strong> have been cited <strong>{fmt(src['citations'])} times</strong> "
        f"in Europe PMC; the most cited, on {esc(top['title'][0].lower() + top['title'][1:].split(':')[0])} "
        f"(<em>{esc(top['journal'])}</em>, {top['year']}){top_rank}. "
        f"He now works as a senior data engineer in Fredericton, New Brunswick."
    )
    chips = "".join(
        f'<li><a class="chip" href="{esc(l["url"])}" rel="me noopener">{id_icon(l["kind"])}{esc(l["label"])}'
        f'{(" <small>" + esc(l["id"]) + "</small>") if l.get("id") and l["kind"] in ("wos", "scopus") else ""}</a></li>'
        for l in cv["links"])
    gh = next((l for l in cv["links"] if l["kind"] == "github"), None)
    github_badge = (f'<a class="orcid-badge" href="{esc(gh["url"])}" rel="me">{id_icon("github")}'
                    f'<span>github.com/{esc(gh.get("id") or gh["url"].rstrip("/").rsplit("/", 1)[-1])}</span></a>') if gh else ""
    dls = cv["downloads"]
    tiles = [
        ("h", "h-index", dsrc["h"], h_sub, "h papers with at least h citations each. m-quotient = h ÷ years since first article."),
        ("articles", "Articles", metrics["articles"], f"{metrics['span'][0]}–{metrics['span'][1]}", "Peer-reviewed journal articles indexed in PubMed."),
        ("coauthors", "Co-authors", metrics["coauthors"], f"{metrics['institutions']} institutions · {metrics['countries']} countries", "Distinct co-authors across all articles."),
        ("top1", "Top-1% papers", metrics["top1"], f"{metrics['top10']} in the top 10%", "Articles in the top 1% of their field, year and type by normalised citations (OpenAlex)."),
        ("fwci", "Mean FWCI", metrics["fwci_mean"], "1.0 = world average", "Field-weighted citation impact (OpenAlex): citations relative to the average for similar papers."),
        ("reach", "Two-step reach", f"{metrics['second_degree'] / 1000:.1f}k", "researchers via co-authors", "Distinct researchers who have published with at least one of Daniel’s co-authors (OpenAlex; lower bound)."),
    ]
    tile_html = "".join(
        f'<div class="tile"><div class="label">{esc(lbl)} <span class="info" title="{esc(tip)}" aria-label="{esc(tip)}">i</span></div>'
        f'<div class="value" data-m="{k}">{esc(fmt(v))}</div><div class="sub" data-m="{k}-sub">{esc(sub)}</div></div>'
        for k, lbl, v, sub, tip in tiles)
    return f"""
<section class="hero" id="overview" aria-labelledby="name">
  <div class="wrap hero-grid">
    <div>
      <p class="eyebrow"><span class="dot" aria-hidden="true"></span>Research profile · updated {esc(metrics.get('generated', ''))}</p>
      <h1 id="name">{esc(p['name'])}</h1>
      <p class="headline">{esc(p['headline'])}</p>
      <div class="meta-row">
        <span>{ICONS['pin']}{esc(p['location'])}</span>
        <a href="mailto:{esc(p['email'])}">{ICONS['mail']}{esc(p['email'])}</a>
        <a class="orcid-badge" href="https://orcid.org/{esc(p['orcid'])}" rel="me">{id_icon('orcid')}<span>orcid.org/{esc(p['orcid'])}</span></a>
        {github_badge}
      </div>
      <p class="bio">{bio}</p>
      <ul class="id-chips" aria-label="Researcher identifiers and profiles">{chips}</ul>
      <div class="cta-row">
        <a class="btn primary" href="{esc(dls[0]['file'])}">{ICONS['download']}Academic CV (PDF)</a>
        <div class="menu">
          <button class="btn" type="button" id="export-btn" aria-haspopup="true" aria-expanded="false" aria-controls="export-menu">{ICONS['quote']}Export citations</button>
          <ul class="menu-list" id="export-menu" hidden>
            <li><a href="files/exports/fitzgerald-publications.bib" download>BibTeX <small>.bib</small></a></li>
            <li><a href="files/exports/fitzgerald-publications.ris" download>RIS — EndNote, Zotero <small>.ris</small></a></li>
            <li><a href="files/exports/fitzgerald-publications.csl.json" download>CSL-JSON <small>.json</small></a></li>
          </ul>
        </div>
        <button class="btn js-only" type="button" id="print-btn">{ICONS['printer']}Print as CV</button>
      </div>
    </div>
    <section class="profile-card" aria-labelledby="pc-title">
      <header>
        <h2 id="pc-title">At a glance</h2>
        <div class="segmented js-only" role="group" aria-label="Citation source">{seg}</div>
      </header>
      <div class="hero-figure">
        <div>
          <div class="label">Citations</div>
          <div class="value" data-m="citations">{fmt(dsrc['citations'])}</div>
          <div class="sub" data-m="citations-sub">{esc(default['name'])} · {esc(default['scope'])}</div>
        </div>
        <svg class="hero-spark" id="hero-spark" role="img" aria-label="Citations per year"></svg>
      </div>
      <div class="tiles">{tile_html}</div>
      <p class="card-note" data-m="note">{esc(default['note'])}</p>
    </section>
  </div>
</section>"""


# ------------------------------------------------------------------- impact
def impact(metrics, chapters) -> str:
    src = metrics["sources"]["epmc"]
    legend = "".join(f'<li><span class="key c-{c["id"]}"></span>{esc(c["short"])} papers <span class="num">({c["years"]})</span></li>'
                     for c in chapters)
    rows = "".join(
        f'<tr><td class="num">{r["year"]}</td>' + "".join(f'<td class="n">{r[c["id"]]}</td>' for c in chapters) +
        f'<td class="n">{r["total"]}</td></tr>' for r in metrics["citations_by_year"])
    max_j = metrics["citing_journals"][0][1]
    journals = "".join(
        f'<li><span class="name" title="{esc(j)}">{esc(j)}</span><span class="track"><span class="fill" style="width:{n / max_j * 100:.1f}%"></span></span><span class="val">{n}</span></li>'
        for j, n in metrics["citing_journals"][:10])
    peak = max(metrics["citations_by_year"], key=lambda r: r["total"])
    return f"""
<section class="section impact-section" id="impact" aria-labelledby="impact-h">
  <div class="wrap">
    <div class="section-head reveal">
      <div>
        <p class="eyebrow">Citation impact</p>
        <h2 id="impact-h">Cited every year since 2003</h2>
        <p class="lede">Every citing article indexed by Europe PMC, by the year it appeared and the career chapter of the paper it cites. Field-normalised indicators come from OpenAlex.</p>
      </div>
    </div>
    <div class="stat-strip reveal">
      <div class="stat"><div class="value">{fmt(metrics['citing_records'])}</div><div class="label">citing articles in {fmt(metrics['citing_journals_n'])} journals</div></div>
      <div class="stat"><div class="value">{peak['total']}</div><div class="label">citations in {peak['year']}, the peak year</div></div>
      <div class="stat"><div class="value">{metrics['fwci_above_1']} of {metrics['fwci_n']}</div><div class="label">articles cited above their field’s world average</div></div>
      <div class="stat"><div class="value">{fmt(metrics['influential'])}</div><div class="label">highly influential citations (Semantic Scholar)</div></div>
    </div>
    <div class="grid">
      <figure class="card reveal" aria-labelledby="cites-h">
        <header>
          <div><h3 id="cites-h">Citations per year</h3><p class="sub">Europe PMC citing articles, stacked by the chapter of the cited paper. {partial_note(metrics)}</p></div>
          <div class="segmented js-only" role="group" aria-label="Citation chart mode">
            <button type="button" data-mode="year" aria-pressed="true">Per year</button>
            <button type="button" data-mode="cumulative" aria-pressed="false">Cumulative</button>
          </div>
        </header>
        <ul class="legend" aria-label="Legend">{legend}</ul>
        <div class="chart chart-h" id="chart-citations" role="img" aria-label="Stacked column chart of citations per year by career chapter"></div>
        <details class="table-toggle"><summary>View as table</summary>
          <div class="table-scroll"><table class="data-table"><thead><tr><th>Year</th>{''.join(f'<th class="n">{esc(c["short"])}</th>' for c in chapters)}<th class="n">Total</th></tr></thead><tbody>{rows}</tbody></table></div>
        </details>
      </figure>
      <div class="grid grid-3">
        <figure class="card reveal" aria-labelledby="h-h">
          <header><div><h3 id="h-h">The h-index, drawn</h3><p class="sub">Articles ranked by citations. {src['h']} articles have at least {src['h']} citations each.</p></div></header>
          <div class="chart" id="chart-hindex" style="height:240px" role="img" aria-label="Ranked citation counts with the h-index square"></div>
          <figcaption>Europe PMC counts; the square marks h = {src['h']}. Highest: {src['max']} citations.</figcaption>
        </figure>
        <figure class="card reveal" aria-labelledby="fwci-h">
          <header><div><h3 id="fwci-h">Impact relative to field</h3><p class="sub">Field-weighted citation impact per article; 1.0 is the world average for papers of the same field, year and type.</p></div></header>
          <div class="chart" id="chart-fwci" style="height:240px" role="img" aria-label="Dot plot of field-weighted citation impact by publication year"></div>
          <figcaption>OpenAlex FWCI. Median {metrics['fwci_median']}, mean {metrics['fwci_mean']}. Log scale.</figcaption>
        </figure>
        <figure class="card reveal" aria-labelledby="journals-h">
          <header><div><h3 id="journals-h">Where the work is cited</h3><p class="sub">Journals publishing the most citing articles.</p></div></header>
          <ul class="barlist">{journals}</ul>
          <figcaption>Top 10 of {fmt(metrics['citing_journals_n'])} journals (Europe PMC).</figcaption>
        </figure>
      </div>
    </div>
  </div>
</section>"""


def partial_note(metrics) -> str:
    return f"{metrics['partial_year']} is a partial year."


# ------------------------------------------------------------------ network
def network(metrics, coauthors, second, chapters) -> str:
    top = coauthors[:10]
    top_list = "".join(
        f'<li><button type="button" data-node="{esc(c["k"])}"><span class="sw c-{c["chapter"]}"></span>'
        f'<span class="t">{esc(c["name"])}</span><span class="cnt">{c["n"]} papers</span></button></li>' for c in top)
    co_by_k = {c["k"]: c for c in coauthors}
    sec_list = "".join(
        f'<li><button type="button" data-node="{esc(s["k"])}"><span class="sw ring"></span>'
        f'<span class="t">{esc(s["name"])}<br><small class="small">via {esc(", ".join(co_by_k[k]["name"].split()[-1] for k, _ in s["via"][:3]))}'
        f'{" +" + str(len(s["via"]) - 3) if len(s["via"]) > 3 else ""}</small></span>'
        f'<span class="cnt">{len(s["via"])} links</span></button></li>' for s in second[:10])
    table = "".join(
        f'<tr><td>{esc(c["name"])}</td><td class="n">{c["n"]}</td><td class="num">{c["years"][0]}{"–" + str(c["years"][1]) if c["years"][1] != c["years"][0] else ""}</td>'
        f'<td>{esc(c["inst"] or "—")}</td></tr>' for c in coauthors)
    legend = ('<li><span class="key dot c-me"></span>Daniel A. Fitzgerald</li>' +
              "".join(f'<li><button type="button" data-chapter="{c["id"]}" aria-pressed="true"><span class="key dot c-{c["id"]}"></span>{esc(c["short"])}</button></li>' for c in chapters) +
              '<li><span class="key ring"></span>Second-degree</li>')
    names = "".join(f'<option value="{esc(c["name"])}"></option>' for c in coauthors)
    return f"""
<section class="section network-section" id="network" aria-labelledby="network-h">
  <div class="wrap">
    <div class="section-head reveal">
      <div>
        <p class="eyebrow">Collaboration network</p>
        <h2 id="network-h">{metrics['coauthors']} co-authors, {metrics['second_degree']:,} researchers two steps away</h2>
        <p class="lede">Co-authors sized by shared articles and coloured by the career chapter in which most of that work happened. Turn on second-degree connections to see the researchers Daniel’s co-authors publish with most, ranked by how many of his co-authors link to them.</p>
      </div>
    </div>
    <div class="card network-shell reveal">
      <div class="network-stage">
        <div class="network-toolbar js-only">
          <div class="segmented" role="group" aria-label="Network depth">
            <button type="button" data-depth="1" aria-pressed="true">Co-authors</button>
            <button type="button" data-depth="2" aria-pressed="false">+ Second degree</button>
          </div>
          <div class="search"><input type="search" id="network-search" list="coauthor-names" placeholder="Find a co-author" aria-label="Find a co-author"></div>
          <datalist id="coauthor-names">{names}</datalist>
        </div>
        <svg id="network-svg" class="js-only" role="application" aria-label="Interactive co-author network. Use the lists beside the graph to explore with a keyboard."></svg>
        <div class="zoom-controls js-only">
          <button class="icon-btn" type="button" data-zoom="in" aria-label="Zoom in">{ICONS['plus']}</button>
          <button class="icon-btn" type="button" data-zoom="out" aria-label="Zoom out">{ICONS['minus']}</button>
          <button class="icon-btn" type="button" data-zoom="reset" aria-label="Reset view">{ICONS['reset']}</button>
        </div>
        <div class="network-legend js-only"><ul class="legend">{legend}</ul></div>
        <noscript><p style="padding:20px">The interactive graph needs JavaScript; the full co-author table is below.</p></noscript>
      </div>
      <aside class="network-panel" id="network-panel" aria-live="polite">
        <div data-panel="default">
          <h3>Strongest collaborators</h3>
          <p class="small">Select a person to see shared articles, years and affiliation.</p>
          <ul class="panel-list">{top_list}</ul>
          <h3 style="margin-top:18px">Strongest second-degree links</h3>
          <p class="small">Not co-authors of Daniel’s — but linked through several of his co-authors.</p>
          <ul class="panel-list">{sec_list}</ul>
        </div>
      </aside>
    </div>
    <div class="grid grid-2" style="margin-top:16px">
      <figure class="card reveal span-2 js-only" aria-labelledby="swim-h">
        <header>
          <div><h3 id="swim-h">Collaboration timeline</h3><p class="sub">The 16 most frequent co-authors: one dot per year with a shared article, sized by the number of articles.</p></div>
          <ul class="legend">{''.join(f'<li><span class="key dot c-{c["id"]}"></span>{esc(c["short"])}</li>' for c in chapters)}</ul>
        </header>
        <div class="chart swimlane" id="chart-swimlane" role="img" aria-label="Collaboration timeline for the most frequent co-authors"></div>
      </figure>
    </div>
    <details class="table-toggle card" style="margin-top:16px">
      <summary>All {metrics['coauthors']} co-authors as a table</summary>
      <div class="table-scroll"><table class="data-table"><thead><tr><th>Co-author</th><th class="n">Shared articles</th><th>Years</th><th>Latest affiliation (OpenAlex)</th></tr></thead><tbody>{table}</tbody></table></div>
    </details>
  </div>
</section>"""


# ------------------------------------------------------------------- places
def places_section(metrics, places_, countries) -> str:
    rows = "".join(f'<tr><td>{esc(p["city"])}, {esc(p["country"])}</td><td class="n">{p["papers"]}</td><td class="n">{p["people"]}</td>'
                   f'<td>{esc("; ".join(p["insts"][:4]))}</td></tr>' for p in places_)
    return f"""
<section class="section places-section" id="places" aria-labelledby="places-h">
  <div class="wrap">
    <div class="section-head reveal">
      <div>
        <p class="eyebrow">Geography</p>
        <h2 id="places-h">{metrics['cities']} cities in {metrics['countries']} countries</h2>
        <p class="lede">Institutions of every author on the {metrics['articles']} articles, grouped by city. The dotted line traces Daniel’s own path: Fredericton → Detroit → Chicago → Nijmegen → Chicago → Fredericton.</p>
      </div>
    </div>
    <figure class="card map reveal" aria-labelledby="map-h">
      <header>
        <div><h3 id="map-h">Collaborating institutions</h3><p class="sub">Dot area = articles with an author at an institution in that city.</p></div>
        <ul class="legend"><li><span class="key dot c-uic"></span>City with collaborating institutions</li><li><span class="key line" style="background:var(--ink)"></span>Career path</li></ul>
      </header>
      <div class="chart" id="chart-map" role="img" aria-label="World map of collaborating institutions and career path"></div>
      <details class="table-toggle"><summary>View as table</summary>
        <div class="table-scroll"><table class="data-table"><thead><tr><th>City</th><th class="n">Articles</th><th class="n">Authors</th><th>Institutions</th></tr></thead><tbody>{rows}</tbody></table></div>
      </details>
    </figure>
  </div>
</section>"""


# ----------------------------------------------------------------- research
def research(tags, metrics) -> str:
    groups = {"region": "Brain regions", "condition": "Conditions & populations", "method": "Methods", "construct": "Constructs"}
    lists = "".join(
        f'<div><h4 class="eyebrow" style="margin:0 0 8px">{esc(groups[dim])}</h4><ul class="barlist">' +
        "".join(f'<li><span class="name">{esc(t["label"])}</span><span class="track"><span class="fill" style="width:{t["n"] / metrics["articles"] * 100:.1f}%"></span></span><span class="val">{t["n"]}</span></li>'
                for t in sorted(items, key=lambda t: -t["n"])) + "</ul></div>"
        for dim, items in tags.items())
    return f"""
<section class="section research-section" id="research" aria-labelledby="research-h">
  <div class="wrap">
    <div class="section-head reveal">
      <div>
        <p class="eyebrow">Research themes</p>
        <h2 id="research-h">Emotion circuits, from healthy brains to anxiety and mood disorders</h2>
        <p class="lede">Brain regions, conditions, methods and constructs, tagged from MeSH headings, author keywords and abstracts. Select a region or a cell to filter the publication list.</p>
      </div>
    </div>
    <div class="grid grid-2">
      <figure class="card reveal" aria-labelledby="brain-h">
        <header><div><h3 id="brain-h">Brain regions studied</h3><p class="sub">Number of articles featuring each region.</p></div></header>
        <div class="brain" id="chart-brain" role="group" aria-label="Brain regions, selectable"></div>
        <figcaption>Schematic midline view; deep and lateral structures (amygdala, insula, striatum) are projected onto it, so positions are approximate.</figcaption>
      </figure>
      <figure class="card reveal" aria-labelledby="matrix-h">
        <header>
          <div><h3 id="matrix-h">Themes over time</h3><p class="sub">Articles per year carrying each tag.</p></div>
          <div class="scale js-only" aria-hidden="true">1<span class="ramp"><span style="background:var(--q150)"></span><span style="background:var(--q300)"></span><span style="background:var(--q450)"></span><span style="background:var(--q600)"></span><span style="background:var(--q700)"></span></span>5+</div>
        </header>
        <div class="chart matrix" id="chart-matrix" role="img" aria-label="Heatmap of themes by year"></div>
      </figure>
    </div>
    <details class="table-toggle card" style="margin-top:16px">
      <summary>All tags with article counts</summary>
      <div class="grid grid-2" style="margin-top:12px">{lists}</div>
    </details>
  </div>
</section>"""


# ------------------------------------------------------------- publications
def pub_badges(p, ch) -> list[str]:
    badges = []
    if p["role"] == "first":
        badges.append('<span class="badge accent">First author</span>')
    if p["top1"]:
        badges.append(f'<span class="badge good" title="Top 1% of its field by normalised citations (OpenAlex)">{ICONS["award"]}Top 1% of field</span>')
    elif p["top10"]:
        badges.append(f'<span class="badge good" title="Top 10% of its field by normalised citations (OpenAlex)">{ICONS["award"]}Top 10% of field</span>')
    if p["oa"]["is_oa"]:
        badges.append(f'<span class="badge" title="Open access ({esc(p["oa"]["status"])})">{ICONS["unlock"]}Open access</span>')
    if p["pdf"]:
        badges.append(f'<span class="badge">{ICONS["file"]}Author PDF</span>')
    for t in p["pubtypes"]:
        if t in ("Randomized Controlled Trial", "Clinical Trial", "Controlled Clinical Trial"):
            badges.append(f'<span class="badge">{esc("RCT" if t.startswith("Randomized") else t)}</span>')
    badges.append(f'<span class="badge" title="Daniel’s affiliation on this article">{esc(p["institution"] or ch["short"])}</span>')
    return badges


def pub_item(p, chapters, co_by_k) -> str:
    ch = {c["id"]: c for c in chapters}[p["chapter"]]
    authors = []
    for a in p["authors"]:
        if a.get("me"):
            authors.append(f'<span class="me">{esc(a["n"])}</span>')
        elif a.get("k") and a["k"] in co_by_k:
            authors.append(f'<button class="au" type="button" data-k="{esc(a["k"])}" title="Show {esc(co_by_k[a["k"]]["name"])} in the network">{esc(a["n"])}</button>')
        else:
            authors.append(esc(a["n"]))
    venue_bits = [f"<em>{esc(p['journal'])}</em>"]
    vol = ""
    if p["volume"]:
        vol = esc(p["volume"]) + (f"({esc(p['issue'])})" if p["issue"] else "")
        if p["pages"]:
            vol += f":{esc(p['pages'])}"
    if vol:
        venue_bits.append(vol)
    venue = " ".join(venue_bits) + f' · PMID <a href="https://pubmed.ncbi.nlm.nih.gov/{p["pmid"]}/">{p["pmid"]}</a>'
    if p["pmcid"]:
        venue += f' · <a href="https://www.ncbi.nlm.nih.gov/pmc/articles/{esc(p["pmcid"])}/">{esc(p["pmcid"])}</a>'

    badges = pub_badges(p, ch)

    abstract = "".join(
        f'<p>{("<b>" + esc(a["label"].title()) + "</b> ") if a["label"] else ""}{esc(a["text"])}</p>' for a in p.get("abstract", []))
    mesh = "".join(f'<li class="{"major" if m["major"] else ""}">{esc(m["t"])}</li>' for m in p["mesh"])
    gs = "https://scholar.google.com/scholar?q=" + html.escape(re.sub(r"\s+", "+", p["title"]), quote=True)
    links = [f'<a href="{paper_path(p)}">Article page</a>', f'<a href="https://doi.org/{esc(p["doi"])}">DOI</a>', f'<a href="https://pubmed.ncbi.nlm.nih.gov/{p["pmid"]}/">PubMed</a>']
    if p["pmcid"]:
        links.append(f'<a href="https://www.ncbi.nlm.nih.gov/pmc/articles/{esc(p["pmcid"])}/">PubMed Central</a>')
    links += [f'<a href="https://europepmc.org/article/MED/{p["pmid"]}">Europe PMC</a>',
              f'<a href="https://openalex.org/works/{esc(p["openalex"])}">OpenAlex</a>']
    if p["s2"]:
        links.append(f'<a href="https://www.semanticscholar.org/paper/{esc(p["s2"])}">Semantic Scholar</a>')
    links.append(f'<a href="{gs}">Google Scholar</a>')
    if p["oa"]["url"]:
        links.append(f'<a href="{esc(p["oa"]["url"])}">Free full text</a>')
    tag_slugs = " ".join(slug(t) for dim in p["tags"].values() for t in dim)
    tldr = f'<p class="tldr"><b>TL;DR</b>{esc(p["tldr"])}</p>' if p["tldr"] else ""
    grants = f'<p class="small" style="font-size:12.5px;color:var(--ink-2);margin-top:8px">Funding: {esc(", ".join(p["grants"]))}</p>' if p["grants"] else ""
    fwci = f'<div class="pub-fwci">FWCI {p["fwci"]:.1f}' + (f' · {p["percentile"]:.0f}th pct' if p["percentile"] is not None else "") + "</div>" if p["fwci"] is not None else ""
    pdf_btn = (f'<a class="btn small" href="{esc(p["pdf"])}" data-pdf="{esc(p["pdf"])}" data-title="{esc(p["title"])}">{ICONS["file"]}PDF</a>'
               if p["pdf"] else "")
    return f"""<li class="pub" id="pmid-{p['pmid']}" data-id="{p['pmid']}" data-year="{p['year']}" data-date="{esc(p['date'] or '')}" data-role="{p['role']}" data-chapter="{p['chapter']}" data-cites="{p['cites']['epmc']}" data-fwci="{p['fwci'] or 0}" data-pdf="{1 if p['pdf'] else 0}" data-oa="{1 if p['oa']['is_oa'] else 0}" data-tags="{esc(tag_slugs)}" data-authors="{esc(' '.join(a.get('k', 'me') for a in p['authors']))}">
  <div class="pub-year">{p['year']}<br><span class="chapter-dot c-{p['chapter']}" title="{esc(ch['label'])}"></span></div>
  <div class="pub-main">
    <h3 class="pub-title"><a href="{paper_path(p)}">{esc(p['title'])}</a></h3>
    <p class="pub-authors">{", ".join(authors)}</p>
    <p class="pub-venue">{venue}</p>
    <div class="badges">{"".join(badges)}</div>
    {tldr}
    <details>
      <summary>Abstract, MeSH terms &amp; links</summary>
      <div class="abstract">{abstract}</div>
      {('<ul class="mesh" aria-label="MeSH terms (asterisk = major topic)">' + mesh + '</ul>') if mesh else ''}
      <div class="pub-links">{" ".join(links)}</div>
      {grants}
    </details>
  </div>
  <div class="pub-side">
    <div class="pub-cites">{p['cites']['epmc']}<small>citations</small></div>
    <svg class="pub-spark js-only" data-spark="{p['pmid']}" role="img" aria-label="Citations per year for this article"></svg>
    {fwci}
    <div class="pub-actions">
      <button class="btn small js-only" type="button" data-cite="{p['pmid']}">{ICONS['quote']}Cite</button>
      {pdf_btn}
    </div>
  </div>
</li>"""


def publications(pubs, metrics, tags, chapters, coauthors) -> str:
    co_by_k = {c["k"]: c for c in coauthors}
    ordered = sorted(pubs, key=lambda p: (-p["cites"]["epmc"], -p["year"]))
    items = "\n".join(pub_item(p, chapters, co_by_k) for p in ordered)
    groups = {"region": "Brain region", "condition": "Condition / population", "method": "Method", "construct": "Construct"}
    theme_opts = "".join(
        f'<optgroup label="{esc(groups[dim])}">' + "".join(f'<option value="{slug(t["label"])}">{esc(t["label"])} ({t["n"]})</option>' for t in items) + "</optgroup>"
        for dim, items in tags.items())
    chapter_opts = "".join(f'<option value="{c["id"]}">{esc(c["short"])} ({c["n"]})</option>' for c in chapters)
    roles = metrics["roles"]
    return f"""
<section class="section" id="publications" aria-labelledby="pubs-h">
  <div class="wrap">
    <div class="section-head reveal">
      <div>
        <p class="eyebrow">Publications</p>
        <h2 id="pubs-h">{metrics['articles']} peer-reviewed articles</h2>
        <p class="lede">Search titles, authors, abstracts and MeSH terms; sort by citations, date or field-weighted impact. {metrics['pdfs']} author copies open in the built-in reader.</p>
      </div>
      <div class="actions">
        <a class="btn small" href="files/exports/fitzgerald-publications.bib" download>{ICONS['download']}BibTeX</a>
        <a class="btn small" href="files/exports/fitzgerald-publications.ris" download>{ICONS['download']}RIS</a>
      </div>
    </div>
    <form class="filters js-only" id="pub-filters" role="search" aria-label="Filter publications" onsubmit="return false">
      <div class="search-box"><input type="search" id="pub-q" placeholder="Search {metrics['articles']} articles — try “amygdala” or “Klumpp”" aria-label="Search publications" autocomplete="off"></div>
      <select id="pub-theme" aria-label="Theme"><option value="">All themes</option>{theme_opts}</select>
      <select id="pub-chapter" aria-label="Career chapter"><option value="">All chapters</option>{chapter_opts}</select>
      <select id="pub-role" aria-label="Author role"><option value="">Any author position</option><option value="first">First author ({roles.get('first', 0)})</option><option value="middle">Co-author ({roles.get('middle', 0)})</option></select>
      <label class="toggle"><input type="checkbox" id="pub-pdf"> PDF</label>
      <label class="toggle"><input type="checkbox" id="pub-oa"> Open access</label>
      <select id="pub-sort" aria-label="Sort by">
        <option value="cites">Most cited</option><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="fwci">Highest FWCI</option><option value="title">Title A–Z</option>
      </select>
    </form>
    <div class="year-hist js-only" id="year-hist" aria-label="Articles per year — select a year to filter"></div>
    <div class="result-bar js-only"><span id="pub-count" aria-live="polite">Showing all {metrics['articles']} articles</span><div class="active-filters" id="active-filters"></div><label class="toggle"><input type="checkbox" id="pub-tldr"> One-line summaries</label></div>
    <ol class="pub-list" id="pub-list">
{items}
    </ol>
    <div class="empty" id="pub-empty" hidden>No articles match these filters. <button class="btn small" type="button" id="pub-clear">Clear filters</button></div>
    <p class="figure-note">Citation counts: Europe PMC ({esc(metrics.get('generated', ''))}). FWCI and field percentiles: OpenAlex. TL;DR summaries are machine-generated by Semantic Scholar. MeSH terms from PubMed; * marks a major topic.</p>
  </div>
</section>"""


# ------------------------------------------------------------------- career
def fmt_month(s: str | None) -> str:
    if not s:
        return "present"
    if len(s) == 4:
        return s
    y, m = s.split("-")
    return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(m) - 1] + " " + y


def career(cv, metrics) -> str:
    colour = {"University of Illinois at Chicago": "var(--s1)", "Radboud University Nijmegen": "var(--s2)",
              "University of Chicago": "var(--s3)", "Wayne State University": "var(--s3)"}
    pos = "".join(
        f'<li class="position" style="--pos-color:{colour.get(p["org"], "var(--ink-3)")}"><div class="when">{fmt_month(p["start"])} – {fmt_month(p["end"])}</div><div class="rail"></div>'
        f'<div class="body"><h3>{esc(p["title"])}</h3><p class="org">{esc(p["org"])} · {esc(p["city"])}</p><p>{esc(p["text"])}</p></div></li>'
        for p in cv["positions"])
    edu = "".join(
        f'<li class="position"><div class="when">{fmt_month(e["start"])} – {fmt_month(e["end"])}</div><div class="rail"></div>'
        f'<div class="body"><h3>{esc(e["degree"])}</h3><p class="org">{esc(e["org"])} · {esc(e["city"])}</p></div></li>'
        for e in cv["education"])
    ws = cv["workshops"][0]
    return f"""
<section class="section" id="career" aria-labelledby="career-h">
  <div class="wrap">
    <div class="section-head reveal">
      <div>
        <p class="eyebrow">Career</p>
        <h2 id="career-h">Positions &amp; education</h2>
        <p class="lede">Fifteen years across four research institutions, followed by a move into software and data engineering.</p>
      </div>
    </div>
    <figure class="card reveal js-only" aria-labelledby="tl-h" style="margin-bottom:16px">
      <header><div><h3 id="tl-h">Timeline</h3><p class="sub">Positions and education, with each published article marked in its year.</p></div></header>
      <div class="chart timeline" id="chart-career" role="img" aria-label="Career timeline"></div>
    </figure>
    <div class="grid grid-2" style="align-items:start">
      <div class="card reveal"><h3 style="margin-bottom:18px">Positions</h3><ol class="positions">{pos}</ol></div>
      <div class="card reveal">
        <h3 style="margin-bottom:18px">Education</h3><ol class="positions">{edu}</ol>
        <h3 style="margin:8px 0 12px">Invited workshop</h3>
        <p style="font-size:14.5px;margin:0"><strong style="font-family:var(--font-serif);font-size:16px">{esc(ws['title'])}</strong><br><span style="color:var(--ink-2)">{esc(ws['org'])}, {esc(ws['city'])} · {esc(ws['days'])}</span></p>
      </div>
    </div>
  </div>
</section>"""


# ------------------------------------------------------------ presentations
def presentations(cv) -> str:
    conf = cv["conferences"]
    by_year = collections.defaultdict(list)
    for c in conf:
        by_year[c["year"]].append(c)

    def authors(s: str) -> str:
        e = esc(s)
        return re.sub(r"(Fitzgerald, D\.(?: ?A\.?)?)", r'<span class="me">\1</span>', e)

    years = "".join(
        f'<li class="talk-year"><h3>{y}</h3><ul>' + "".join(
            f'<li><div class="talk-title">{esc(c["title"])}</div><div class="talk-meta"><span class="soc">{esc(c["society"])}</span>'
            f'{esc(c["kind"])} · {esc(c["meeting"])}, {esc(c["location"])} · {esc(c["month"])}<br>{authors(c["authors"])}</div></li>'
            for c in items) + "</ul></li>"
        for y, items in sorted(by_year.items(), reverse=True))
    soc = collections.Counter(c["society"] for c in conf)
    names = {"OHBM": "Organization for Human Brain Mapping", "SfN": "Society for Neuroscience", "ACNP": "American College of Neuropsychopharmacology",
             "SOBP": "Society of Biological Psychiatry", "CNS": "Cognitive Neuroscience Society", "ISMRM": "Int. Society for Magnetic Resonance in Medicine",
             "NVvP": "Netherlands Psychiatric Association", "WCBCT": "World Congress of Behavioral & Cognitive Therapies", "BABCP": "British Assoc. for Behavioural & Cognitive Psychotherapies",
             "SPR": "Society for Psychophysiological Research", "ANA": "American Neurological Association", "CPDD": "College on Problems of Drug Dependence"}
    mx = max(soc.values())
    soc_list = "".join(
        f'<li><span class="name" title="{esc(names.get(s, s))}">{esc(s)} <span style="color:var(--ink-2)">· {esc(names.get(s, s))}</span></span><span class="track"><span class="fill" style="width:{n / mx * 100:.0f}%"></span></span><span class="val">{n}</span></li>'
        for s, n in soc.most_common())
    first = sum(c["first_author"] for c in conf)
    kinds = collections.Counter(c["kind"] for c in conf)
    span = f"{min(c['year'] for c in conf)}–{max(c['year'] for c in conf)}"
    return f"""
<section class="section" id="presentations" aria-labelledby="talks-h">
  <div class="wrap">
    <div class="section-head reveal">
      <div>
        <p class="eyebrow">Conference presentations</p>
        <h2 id="talks-h">{len(conf)} posters and talks, {span}</h2>
        <p class="lede">{kinds['Poster']} posters, {kinds['Talk'] + kinds['Presentation']} oral presentations; {first} as first author.</p>
      </div>
    </div>
    <div class="grid grid-talks" id="talks-grid">
      <div class="card reveal talks-card collapsed" id="talks-card"><ol class="talks">{years}</ol>
        <button class="btn small js-only" type="button" id="talks-more" aria-expanded="false" aria-controls="talks-card">Show all {len(conf)} presentations</button></div>
      <figure class="card reveal talks-side">
        <header><div><h3>By society</h3><p class="sub">Meetings where the work was presented.</p></div></header>
        <ul class="barlist" style="--name-w:60%">{soc_list}</ul>
      </figure>
    </div>
  </div>
</section>"""


# --------------------------------------------------------------------- more
def born_text(s: str) -> str:
    """'1979-06-04, Fredericton, New Brunswick' -> '4 June 1979, Fredericton, New Brunswick'."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(.*)", s)
    if not m:
        return s
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    return f"{int(m[3])} {months[int(m[2]) - 1]} {m[1]}{m[4]}"


def more(cv, metrics) -> str:
    skills = "".join(f'<div class="skill-group"><h3>{esc(g)}</h3><ul>' + "".join(f"<li>{esc(s)}</li>" for s in items) + "</ul></div>"
                     for g, items in cv["skills"].items())
    links = "".join(f'<li><a href="{esc(l["url"])}" rel="me noopener">{id_icon(l["kind"])}<span>{esc(l["label"])}<small>{esc(l.get("id") or l["url"].split("//")[1].split("/")[0])}</small></span></a></li>'
                    for l in cv["links"])
    ventures = "".join(f'<li><a href="{esc(v["url"])}" rel="noopener">{ICONS["link"]}<span>{esc(v["label"])}<small>{esc(v["url"].split("//")[1])}</small></span></a></li>'
                       for v in cv["ventures"])
    dls = "".join(f'<li><a href="{esc(d["file"])}"><span>{esc(d["label"])}</span><small>{esc(d["kind"])}</small></a></li>' for d in cv["downloads"])
    dls += ('<li><a href="files/exports/fitzgerald-publications.bib" download><span>All publications</span><small>BibTeX</small></a></li>'
            '<li><a href="files/exports/fitzgerald-publications.ris" download><span>All publications</span><small>RIS</small></a></li>'
            '<li><a href="files/exports/fitzgerald-publications.csl.json" download><span>All publications</span><small>CSL-JSON</small></a></li>')
    per = cv["personal"]
    return f"""
<section class="section" id="more" aria-labelledby="more-h">
  <div class="wrap">
    <div class="section-head reveal"><div><p class="eyebrow">Skills, links &amp; downloads</p><h2 id="more-h">Everything else</h2></div></div>
    <div class="grid grid-3" style="align-items:start">
      <div class="card reveal" style="display:grid;gap:18px;align-content:start">{skills}
        <div class="skill-group"><h3>Personal</h3><p style="font-size:14px;margin:0">Born {esc(born_text(per['born']))} · {esc(per['nationality'])} · {esc(" & ".join(cv['profile']['languages']))}</p></div>
      </div>
      <div class="card reveal"><h3 style="margin-bottom:12px">Profiles &amp; identifiers</h3><ul class="link-grid">{links}</ul>
        <h3 style="margin:18px 0 12px">Ventures</h3><ul class="link-grid">{ventures}</ul></div>
      <div class="card reveal print-hide"><h3 style="margin-bottom:12px">Downloads</h3><ul class="dl-list">{dls}</ul></div>
    </div>
  </div>
</section>"""


def signoff(cv, home) -> str:
    p = cv["profile"]
    _, nick = names(p)
    gh = next((l for l in cv["links"] if l["kind"] == "github"), None)
    bits = [f'<a href="{home}">{esc(p["name"])}{esc(f" ({nick})" if nick else "")}</a>', esc(p["location"])]
    if gh:
        bits.append(f'<a href="{esc(gh["url"])}" rel="me">GitHub: {esc(gh.get("id") or gh["url"])}</a>')
    return '<p class="signoff">' + " · ".join(bits) + "</p>"


def footer(meta, metrics, cv) -> str:
    return f"""
</main>
<footer class="site-footer">
  <div class="wrap cols">
    <div>
      <h2>About this page</h2>
      <p>Built from open scholarly data — <a href="https://pubmed.ncbi.nlm.nih.gov/">PubMed</a>, <a href="https://europepmc.org/">Europe PMC</a>, <a href="https://openalex.org/">OpenAlex</a> and <a href="https://www.semanticscholar.org/">Semantic Scholar</a> — snapshotted on {esc(meta['fetched'])} and rendered as a static page. No cookies, trackers or third-party requests; every chart has a table view, and the whole page works without JavaScript and prints as a conventional CV.</p>
      <p>Full texts marked PDF are the author’s own copies.</p>
    </div>
    <div>
      <h2>Definitions</h2>
      <p><b>h-index</b>: h articles with ≥ h citations each. <b>FWCI</b>: citations relative to the world average for the same field, year and type (OpenAlex). <b>Second-degree</b>: researchers who have published with one of Daniel’s co-authors but not with Daniel; split author records merged by name. <b>Themes</b>: rule-based tags from MeSH, keywords and abstracts.</p>
    </div>
  </div>
  <div class="wrap">{signoff(cv, "#overview")}</div>
</footer>"""


def dialogs() -> str:
    return f"""
<dialog id="cite-dialog" aria-labelledby="cite-title">
  <div class="dialog-head"><h2 id="cite-title">Cite this article</h2><button class="icon-btn" type="button" data-close aria-label="Close">{ICONS['x']}</button></div>
  <div class="dialog-body">
    <div class="segmented" role="tablist" aria-label="Citation format">
      <button type="button" role="tab" data-fmt="apa" aria-pressed="true">APA</button>
      <button type="button" role="tab" data-fmt="vancouver" aria-pressed="false">Vancouver / NLM</button>
      <button type="button" role="tab" data-fmt="bibtex" aria-pressed="false">BibTeX</button>
      <button type="button" role="tab" data-fmt="ris" aria-pressed="false">RIS</button>
    </div>
    <pre class="cite-text" id="cite-text" tabindex="0"></pre>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn primary small" type="button" id="cite-copy">Copy to clipboard</button><button class="btn small" type="button" id="cite-download">Download file</button></div>
  </div>
</dialog>
<dialog id="pdf-dialog" aria-labelledby="pdf-title">
  <div class="dialog-head"><h2 id="pdf-title">Article</h2><div style="display:flex;gap:8px"><a class="btn small" id="pdf-open" href="#" target="_blank" rel="noopener">Open in new tab</a><button class="icon-btn" type="button" data-close aria-label="Close">{ICONS['x']}</button></div></div>
  <iframe id="pdf-frame" title="Article PDF"></iframe>
</dialog>
<dialog id="palette" aria-label="Search the profile">
  <div class="palette-input">{ICONS['search']}<input id="palette-q" type="text" aria-label="Search this profile" placeholder="Search articles, co-authors, sections, actions…" role="combobox" aria-expanded="true" aria-controls="palette-results" aria-autocomplete="list" autocomplete="off"></div>
  <ul class="palette-results" id="palette-results" role="listbox"></ul>
  <div class="palette-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> navigate</span><span><kbd>↵</kbd> open</span><span><kbd>esc</kbd> close</span></div>
</dialog>
<div class="tooltip" id="tooltip" role="tooltip"></div>
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<script src="assets/data/profile.js?v={ASSET_VERSION}" defer></script>
<script src="assets/js/core.js?v={ASSET_VERSION}" defer></script>
<script src="assets/js/charts.js?v={ASSET_VERSION}" defer></script>
<script src="assets/js/network.js?v={ASSET_VERSION}" defer></script>
<script src="assets/js/geo.js?v={ASSET_VERSION}" defer></script>
<script src="assets/js/explorer.js?v={ASSET_VERSION}" defer></script>
<script src="assets/js/app.js?v={ASSET_VERSION}" defer></script>
</body>
</html>
"""


def render_page(*, pubs, coauthors, second, metrics, tags, places, countries, cv, chapters, meta) -> str:
    metrics = {**metrics, "generated": meta["fetched"]}
    return "".join([
        head(cv, metrics, pubs, meta),
        header(cv),
        hero(cv, metrics, pubs, coauthors),
        impact(metrics, chapters),
        network(metrics, coauthors, second, chapters),
        places_section(metrics, places, countries),
        research(tags, metrics),
        publications(pubs, metrics, tags, chapters, coauthors),
        career(cv, metrics),
        presentations(cv),
        more(cv, metrics),
        footer(meta, metrics, cv),
        dialogs(),
    ])


# ------------------------------------------------------------ article pages
# One static page per article at papers/<slug>/ with the Highwire Press citation_* tags Google Scholar reads,
# ScholarlyArticle + BreadcrumbList structured data, the abstract, and links back into the profile.
def _fore_full(fore: str) -> str:
    return " ".join(w + "." if len(w) == 1 else w for w in fore.split())


def _short_authors(p) -> str:
    au = p["authors"]
    last = lambda a: a.get("last") or a["n"].split()[0]  # noqa: E731
    if len(au) == 1:
        return last(au[0])
    if len(au) == 2:
        return f"{last(au[0])} & {last(au[1])}"
    return f"{last(au[0])} et al."


def _clip(text: str, n: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _related(p, pubs, k=4) -> list:
    mine = {t for dim in p["tags"].values() for t in dim}
    def score(q):
        theirs = {t for dim in q["tags"].values() for t in dim}
        return (len(mine & theirs) + (1 if q["chapter"] == p["chapter"] else 0), q["cites"]["epmc"])
    return sorted((q for q in pubs if q is not p), key=score, reverse=True)[:k]


def paper_page(p, *, pubs, cv, chapters, coauthors, meta, prev=None, nxt=None) -> str:
    prof = cv["profile"]
    site = prof.get("site_url", "")
    _, nick = names(prof)
    home = "../../"
    url = site + paper_path(p) if site else ""
    ch = {c["id"]: c for c in chapters}[p["chapter"]]
    co_by_k = {c["k"]: c for c in coauthors}
    who = _short_authors(p)
    page_title = f"{p['title']} — {who} ({p['year']}), {p['journal']}"
    abstract_text = " ".join(a["text"] for a in p.get("abstract", []))
    desc = _clip(f"{who} ({p['year']}), {p['journal']}. {p['tldr'] or abstract_text}", 300)

    # Highwire Press tags (Google Scholar inclusion guidelines)
    first, _, last = (p["pages"] or "").partition("–")
    hw = [("citation_title", p["title"])]
    hw += [("citation_author", f"{a['last']}, {_fore_full(a['fore'])}" if a.get("last") and a.get("fore") else a["n"])
           for a in p["authors"]]
    hw += [("citation_publication_date", (p.get("date") or str(p["year"])).replace("-", "/")),
           ("citation_journal_title", p["journal"]), ("citation_journal_abbrev", p["journal_iso"]),
           ("citation_volume", p["volume"]), ("citation_issue", p["issue"]),
           ("citation_firstpage", first), ("citation_lastpage", last),
           ("citation_doi", p["doi"]), ("citation_pmid", p["pmid"]),
           ("citation_abstract_html_url", url), ("citation_language", "en")]
    if p["pdf"]:
        hw.append(("citation_pdf_url", (site or home) + p["pdf"]))
    highwire = "\n".join(f'<meta name="{k}" content="{esc(v)}">' for k, v in hw if v)

    art = article_ld(p, site, with_abstract=True)
    art["mainEntityOfPage"] = url
    if p["pdf"]:
        art["encoding"] = {"@type": "MediaObject", "encodingFormat": "application/pdf", "contentUrl": site + p["pdf"]}
    graph = [art,
             {"@type": "Person", "@id": f"{site}#person", "name": prof["name"], "alternateName": prof.get("aka", []),
              "url": site, "sameAs": [l["url"] for l in cv["links"]]},
             {"@type": "BreadcrumbList", "itemListElement": [
                 {"@type": "ListItem", "position": 1, "name": prof["name"], "item": site},
                 {"@type": "ListItem", "position": 2, "name": "Publications", "item": f"{site}#publications"},
                 {"@type": "ListItem", "position": 3, "name": p["title"], "item": url}]}]

    authors = []
    for a in p["authors"]:
        if a.get("me"):
            authors.append(f'<a class="me" href="{home}">{esc(a["n"])}</a>')
        elif a.get("k") in co_by_k:
            authors.append(f'<a href="{home}?author={esc(a["k"])}" title="All articles with {esc(co_by_k[a["k"]]["name"])}">{esc(a["n"])}</a>')
        else:
            authors.append(esc(a["n"]))
    vol = ""
    if p["volume"]:
        vol = esc(p["volume"]) + (f"({esc(p['issue'])})" if p["issue"] else "") + (f":{esc(p['pages'])}" if p["pages"] else "")
    venue = f"<em>{esc(p['journal'])}</em>" + (f" {vol}" if vol else "") + f" · {p['year']}"

    actions = []
    if p["pdf"]:
        actions.append(f'<a class="btn primary" href="{home}{esc(p["pdf"])}">{ICONS["file"]}Author PDF</a>')
    actions.append(f'<a class="btn" href="https://doi.org/{esc(p["doi"])}">{ICONS["link"]}Publisher (DOI)</a>')
    actions.append(f'<a class="btn" href="https://pubmed.ncbi.nlm.nih.gov/{p["pmid"]}/">PubMed</a>')
    if p["pmcid"]:
        actions.append(f'<a class="btn" href="https://www.ncbi.nlm.nih.gov/pmc/articles/{esc(p["pmcid"])}/">PubMed Central</a>')

    stats = [("Citations · Europe PMC", fmt(p["cites"]["epmc"])), ("Citations · OpenAlex", fmt(p["cites"]["openalex"])),
             ("Citations · Semantic Scholar", fmt(p["cites"]["s2"]))]
    if p["fwci"] is not None:
        stats.append(("Field-weighted impact", f"{p['fwci']:.1f}" + (f" · {p['percentile']:.0f}th pct" if p["percentile"] is not None else "")))
    stats_html = "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in stats)

    abstract = "".join(f'<p>{("<b>" + esc(a["label"].title()) + "</b> ") if a["label"] else ""}{esc(a["text"])}</p>'
                       for a in p.get("abstract", []))
    mesh = "".join(f'<li class="{"major" if m["major"] else ""}">{esc(m["t"])}</li>' for m in p["mesh"])
    gs = "https://scholar.google.com/scholar?q=" + html.escape(re.sub(r"\s+", "+", p["title"]), quote=True)
    more_links = [f'<a href="https://europepmc.org/article/MED/{p["pmid"]}">Europe PMC</a>',
                  f'<a href="https://openalex.org/works/{esc(p["openalex"])}">OpenAlex</a>']
    if p["s2"]:
        more_links.append(f'<a href="https://www.semanticscholar.org/paper/{esc(p["s2"])}">Semantic Scholar</a>')
    more_links.append(f'<a href="{gs}">Google Scholar</a>')
    if p["oa"]["url"]:
        more_links.append(f'<a href="{esc(p["oa"]["url"])}">Free full text</a>')

    related = "".join(f'<li><a href="{home}{paper_path(q)}">{esc(q["title"])}<small>{esc(_short_authors(q))} · '
                      f'<em>{esc(q["journal"])}</em> · {q["year"]}</small></a></li>' for q in _related(p, pubs))
    pn = []
    if prev:
        pn.append(f'<a href="{home}{paper_path(prev)}" rel="prev">← {prev["year"]}: {esc(_clip(prev["title"], 60))}</a>')
    if nxt:
        pn.append(f'<a href="{home}{paper_path(nxt)}" rel="next">{nxt["year"]}: {esc(_clip(nxt["title"], 60))} →</a>')
    tldr = f'<p class="tldr"><b>TL;DR</b>{esc(p["tldr"])}</p>' if p["tldr"] else ""
    grants = f'<h2>Funding</h2><p class="small-note">{esc(", ".join(p["grants"]))}</p>' if p["grants"] else ""
    canonical = f'<link rel="canonical" href="{esc(url)}">\n<meta property="og:url" content="{esc(url)}">\n' if url else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(page_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="index, follow">
<meta name="color-scheme" content="light dark">
{canonical}<meta property="og:type" content="article">
<meta property="og:site_name" content="{esc(prof['given'] + ' ' + prof['family'])}">
<meta property="og:title" content="{esc(p['title'])}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{esc(site)}assets/img/og-card.png">
<meta property="article:published_time" content="{esc(p.get('date') or str(p['year']))}">
<meta name="twitter:card" content="summary">
{highwire}
<link rel="icon" href="{FAVICON}">
<link rel="stylesheet" href="{home}assets/css/site.css?v={ASSET_VERSION}">
{THEME_BOOT}
<script type="application/ld+json">{json_ld(graph)}</script>
<script defer src="/_vercel/insights/script.js"></script>
</head>
<body class="paper-page">
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="{home}"><span class="monogram" aria-hidden="true">DF</span><span class="brand-name">{esc(prof['name'])}</span></a>
    <nav class="nav" aria-label="Profile"><a href="{home}#overview">Profile</a><a href="{home}#publications">Publications</a><a href="{home}#network">Co-authors</a></nav>
  </div>
</header>
<main id="main" class="wrap paper">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="{home}">{esc(prof['name'])}</a><span aria-hidden="true">›</span><a href="{home}#publications">Publications</a><span aria-hidden="true">›</span><span aria-current="page">{p['year']} · {esc(p['journal_iso'] or p['journal'])}</span></nav>
  <article class="paper-main">
    <p class="eyebrow"><span class="chapter-dot c-{p['chapter']}" aria-hidden="true"></span>{esc(ch['label'])} · {p['year']}</p>
    <h1>{esc(p['title'])}</h1>
    <p class="pub-authors">{", ".join(authors)}</p>
    <p class="pub-venue">{venue} · PMID {p['pmid']} · DOI {esc(p['doi'])}</p>
    <div class="badges">{"".join(pub_badges(p, ch))}</div>
    <div class="paper-actions">{"".join(actions)}</div>
    <dl class="paper-stats">{stats_html}</dl>
    {tldr}
    <h2>Abstract</h2>
    <div class="abstract">{abstract or '<p>No abstract is available for this article.</p>'}</div>
    {('<h2>MeSH terms</h2><ul class="mesh" aria-label="MeSH terms (asterisk = major topic)">' + mesh + '</ul>') if mesh else ''}
    {grants}
    <h2>Cite</h2>
    <p class="cite-apa">{esc(p['cite']['apa'])}</p>
    <details class="cite-more"><summary>BibTeX</summary><pre>{esc(p['cite']['bibtex'])}</pre></details>
    <details class="cite-more"><summary>Vancouver</summary><pre>{esc(p['cite']['vancouver'])}</pre></details>
    <h2>Elsewhere</h2>
    <div class="pub-links">{" ".join(more_links)}</div>
    <nav class="paper-nav" aria-label="Older and newer articles">{"".join(pn)}</nav>
  </article>
  <aside class="paper-side">
    <div class="card">
      <h2>About the author</h2>
      <p><a href="{home}">{esc(prof['name'])}</a>{esc(f' ({nick})' if nick else '')} — {esc(prof['headline'])}. {esc(prof['location'])}.</p>
      <p><a class="btn small" href="{home}">Full research profile</a></p>
    </div>
    <div class="card">
      <h2>Related articles</h2>
      <ul class="related">{related}</ul>
    </div>
  </aside>
</main>
<footer class="site-footer"><div class="wrap">{signoff(cv, home)}</div></footer>
</body>
</html>
"""


def paper_pages(*, pubs, cv, chapters, coauthors, meta) -> dict[str, str]:
    """{'papers/<slug>/index.html': html} for every article, linked oldest → newest."""
    order = sorted(pubs, key=lambda q: (q.get("date") or str(q["year"]), q["pmid"]))
    out = {}
    for i, q in enumerate(order):
        out[paper_path(q) + "index.html"] = paper_page(
            q, pubs=pubs, cv=cv, chapters=chapters, coauthors=coauthors, meta=meta,
            prev=order[i - 1] if i else None, nxt=order[i + 1] if i + 1 < len(order) else None)
    return out
