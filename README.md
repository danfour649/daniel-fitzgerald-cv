# Daniel A. Fitzgerald — research profile & academic CV

A static, single-page research profile built from open scholarly data. It
works offline from `file://`, sends no requests to third-party services
when viewed, and is a complete CV without JavaScript (and when printed).

**Open `index.html`** in a browser, or serve the folder with any static host
(GitHub Pages, Netlify, `python3 -m http.server`).

## What is on the page

| Section | What it shows | Source |
|---|---|---|
| Overview | Bio, identifiers, headline metrics with a switch between Europe PMC, OpenAlex, Semantic Scholar and Google Scholar counts | all |
| Impact | Citations per year stacked by career chapter, the h-index square, field-weighted impact (FWCI) per article, the journals that cite the work | Europe PMC, OpenAlex |
| Network | Force-directed co-author graph; a toggle adds second-degree connections (co-authors' strongest collaborators); collaboration timeline | OpenAlex, PubMed |
| Geography | Equal Earth map of the cities of every author's institution, plus the career path | OpenAlex, Natural Earth |
| Themes | Brain regions studied (schematic), and conditions, methods and constructs over time | MeSH, keywords, abstracts |
| Publications | Search, filters, sort, per-year histogram, shareable URLs (`?theme=…&year=…`), per-article citation sparklines, TL;DR summaries, abstracts and MeSH terms, cite dialog (APA, Vancouver, BibTeX, RIS), built-in PDF reader | PubMed, Europe PMC, OpenAlex, Semantic Scholar |
| Career, Presentations, Everything else | Positions, education, 32 conference presentations, skills, profiles and downloads | `data/cv.json` |

Keyboard: <kbd>Ctrl</kbd>/<kbd>⌘</kbd>+<kbd>K</kbd> or <kbd>/</kbd> opens a
command palette that searches articles, co-authors, themes, sections and
actions. Every chart has a table view or an equivalent list; the page honours
dark mode, reduced motion and forced colours, and has a print stylesheet
that produces a conventional CV.

## Layout

```
index.html                 generated — do not edit by hand
papers/<year>-<title>/     generated — one page per article, with Google Scholar citation_* tags
sitemap.xml, robots.txt    generated — for search engines
llms.txt                   generated — plain-text summary for AI assistants
vercel.json                hosting: trailing-slash URLs for the article pages
assets/css/site.css        design system, components, dark mode, print
assets/js/core.js          shared helpers (SVG, scales, tooltips, events)
assets/js/charts.js        impact, h-index, FWCI, timeline, career charts
assets/js/network.js       co-author network (force layout written for this page)
assets/js/geo.js           brain schematic and world map
assets/js/explorer.js      publication search/filter/sort, cite dialog, PDF reader
assets/js/app.js           page wiring and the command palette
assets/data/profile.js     generated data used by the scripts
assets/img/og-card.png     generated link-preview image
files/exports/             generated BibTeX, RIS and CSL-JSON of all articles
files/papers/              author copies of the articles (PDF)
files/Daniel-Fitzgerald-Academic-CV-long-form.pdf  generated — printed from the page
data/publications.seed.json  the DOIs that make up the publication record
data/cv.json               hand-maintained CV content (positions, talks, links…)
data/raw/                  snapshot of the fetched scholarly data
scripts/                   fetch, build and render scripts
```

## Updating

Python 3.10+. The build uses only the standard library; the fetcher also
needs `requests` (`pip install requests`). Node with Playwright is needed only
for the link-preview image and the CV PDF.

```sh
# 1. refresh the scholarly data snapshot (PubMed, OpenAlex, Europe PMC,
#    Semantic Scholar); cached in .cache/, --refresh ignores the cache
python3 scripts/fetch_data.py --refresh

# 2. rebuild index.html, the article pages, sitemap/robots/llms.txt,
#    assets/data/profile.js and the citation exports
python3 scripts/build.py

# 3. regenerate the 1200×630 link-preview image and the long-form CV PDF
#    (the PDF is the page's print layout, publications newest first)
node scripts/og_card.js
node scripts/cv_pdf.js
```

- **Add an article:** append its DOI (and PDF path, if any) to
  `data/publications.seed.json`, then run steps 1–3.
- **Edit CV content** (positions, talks, skills, links): edit `data/cv.json`,
  then run steps 2–3.

## Search engines

- The page title, description and structured data (schema.org `ProfilePage`,
  `Person` with `alternateName`, `WebSite`) lead with the names people search
  for and the city. The aliases live in `profile.aka` in `data/cv.json`.
- Each article has its own page under `papers/`, with the Highwire Press
  `citation_*` tags Google Scholar reads (including `citation_pdf_url` where an
  author PDF exists), `ScholarlyArticle` and `BreadcrumbList` data, and the
  abstract. Publication titles on the main page link to these pages.
- `sitemap.xml` lists the main page and every article page; `robots.txt` points
  to it. After a deploy, submit the sitemap in Google Search Console and Bing
  Webmaster Tools.

## Notes on the numbers

- **Citation counts differ by index.** Europe PMC counts citing records in
  PubMed-indexed literature and is the most conservative; OpenAlex and
  Semantic Scholar index more broadly; Google Scholar figures are as
  reported on the Scholar profile and cover items beyond these 41 articles.
- **FWCI** (field-weighted citation impact) and field percentiles come from
  OpenAlex; 1.0 is the world average for papers of the same field, year and
  type.
- **Co-authors** are matched by OpenAlex author ID and merged by name where
  IDs split. **Second-degree** researchers are the top collaborators of each
  co-author (OpenAlex), excluding first-degree co-authors; the reach figure is
  a lower bound because only each co-author's 200 most frequent collaborators
  are counted.
- **Themes** are rule-based tags from MeSH headings, author keywords and
  abstract mentions; brain-region positions in the schematic are approximate.
- **TL;DR summaries** are machine-generated by Semantic Scholar.
