# Delhi NCR Fitness Centre Market Intelligence

**End-to-end data pipeline for scraping, cleaning, geocoding, and analyzing fitness-centre
listings across Delhi NCR (Delhi, Gurugram, Noida, Faridabad, Ghaziabad), culminating in
geospatial density analysis, market-saturation modeling, and business-opportunity insights.**

Author: Sandipan Acharya | Web Scraping & Data Analysis

---

## 1. Project Overview

This project answers a single business question — *"Where in Delhi NCR should a new fitness
business open, and in what category?"* — by independently collecting real listing data (name,
address, rating, reviews, category, contact info) for nine types of fitness establishments,
cleaning and geocoding it, and running spatial + statistical analysis to surface underserved
localities, saturated markets, and category-level demand gaps.

The nine fitness-centre categories tracked:
`Gym / Fitness Studio` · `Yoga Centre` · `Dance / Zumba Studio` · `CrossFit Box` ·
`Calisthenics Park / Training Centre` · `Pilates Studio` · `Karate Dojo` ·
`Taekwondo Academy` · `Kickboxing Studio`

All data was sourced from **Sulekha.com**, a free-to-access Indian business directory, using a
browser-automation scraper (no paid APIs, no billing account, no API keys required anywhere in
this pipeline).

---

## 2. Pipeline Architecture

The project runs as a linear ETL + analysis pipeline. Each stage's output is the next stage's
input, and every stage persists its output to disk so the pipeline is resumable at any point —
you never need to re-run an earlier stage to recover from a failure in a later one.

## Project Workflow

This project follows a four-stage ETL and geospatial analytics pipeline for fitness-centre data.

```text
┌──────────────────────────┐
│ sulekha_scraper.py       │
│ Stage 1: Extraction      │
└──────────┬───────────────┘
           │
           │ Playwright browser automation + BeautifulSoup parsing
           │ Extracts business details for each city × category combination
           ▼
Scraper_ETL/Metadata/{category}/sulekha_{city}_{category}_detailed.csv
           │
           ▼
┌──────────────────────────┐
│ masterfile_colate.py     │
│ Stage 2: Load            │
└──────────┬───────────────┘
           │
           │ Concatenates all city/category-level CSV files
           ▼
Data/raw_masterfile.csv
           │
           ▼
┌──────────────────────────┐
│ primary_analytics.ipynb  │
│ Stage 3: Clean + Geocode │
└──────────┬───────────────┘
           │
           │ • Cleans and standardizes records
           │ • Removes duplicate businesses
           │ • Filters irrelevant records
           │ • Removes rows without rating/review information
           │ • Geocodes businesses using Geopy and Nominatim
           │
           │ Crash-safe checkpoints:
           ▼
Geopy_backup_fallback/fitness_geocode_checkpoint.csv
           │
           │ Updated every 20 processed records
           ▼
Geopy_backup_fallback/fitness_centres_geocoded.csv
           │
           │ Final geocoded backup output
           ▼
Data/cleaned_masterfile.csv
           │
           ▼
┌──────────────────────────┐
│ Business_insights.ipynb  │
│ Stage 4: Analysis/Report │
└──────────────────────────┘
           │
           │ • H3 geospatial density analysis
           │ • Market saturation modelling
           │ • Rating and review analysis
           │ • Category-level analysis
           │ • Executive summary and business insights
           ▼
Final analytics outputs, maps, charts, and reports
```

### Pipeline Stages

| Stage                    | File                      | Purpose                                                             | Output                                        |
| ------------------------ | ------------------------- | ------------------------------------------------------------------- | --------------------------------------------- |
| **1. Extraction**        | `sulekha_scraper.py`      | Scrapes fitness-centre listings using Playwright and BeautifulSoup. | Individual city/category CSV files            |
| **2. Load**              | `masterfile_colate.py`    | Combines all extracted CSV files into one consolidated dataset.     | `Data/raw_masterfile.csv`                     |
| **3. Clean + Geocode**   | `primary_analytics.ipynb` | Cleans, deduplicates, filters, and geocodes business records.       | `Data/cleaned_masterfile.csv`                 |
| **4. Analysis + Report** | `Business_insights.ipynb` | Performs spatial, rating, category, and saturation analysis.        | Maps, charts, insights, and executive summary |

### Directory Structure

```text
project-root/
│
├── Scraper_ETL/
│   ├── sulekha_scraper.py  
│   ├── masterfile_colate.py
│   └── Metadata/
│       └── {category}/
│           └── sulekha_{city}_{category}_detailed.csv
│
├── Data/
│   ├── raw_masterfile.csv
│   └── cleaned_masterfile.csv
│
├── Geopy_backup_fallback/
│   ├── fitness_geocode_checkpoint.csv
│   └── fitness_centres_geocoded.csv
│
├── Analytics/
│   ├── charts/
│   │   └── {Analytical charts & graphs}
│   ├──primary_analytics.ipynb
│   └──Business_insights.ipynb
│
├── Deliverables/
│   ├── delhi_ncr_fitness_data.csv
│   ├── delhi_ncr_fitness_data.xlsx
│   └── PDF Report
│

```

### 3. Crash Recovery

The geocoding stage creates a checkpoint file every 20 processed records:

```text
Geopy_backup_fallback/fitness_geocode_checkpoint.csv
```

If the notebook stops because of a network failure, API delay, system shutdown, or rate-limit issue, rerun the geocoding section. The workflow can resume from the latest saved checkpoint instead of geocoding every business again.


### 3.1 Why this staged design, specifically

- **Extraction and analysis are fully decoupled.** The scraper knows nothing about categories'
  business meaning or geocoding — it just extracts what's on the page. This means the scraper
  can be re-run independently (e.g. to refresh stale listings) without touching a single line of
  analysis code, and the analysis notebooks can be re-run against a frozen CSV snapshot without
  needing a live browser session at all.
- **A collation step exists as its own script (`masterfile_colate.py`) rather than being folded
  into the scraper.** The scraper runs once per (city, category) pair and produces one file per
  run; keeping collation separate means you can re-scrape a single failed city/category
  combination and re-run collation alone to rebuild the master file, instead of re-running the
  entire multi-hour scrape.
- **Cleaning/geocoding (`primary_analytics.ipynb`) is separated from insight generation
  (`Business_insights.ipynb`).** Geocoding 1000+ addresses against a free, rate-limited public
  API takes 20–30+ minutes and is the single most failure-prone step in the pipeline (network
  blips, 429 rate-limit errors, OSM server overload). Isolating it into its own notebook means a
  failure there never risks corrupting or re-triggering the (fast, deterministic) statistical
  analysis in `Business_insights.ipynb` — that notebook simply reads the already-finished
  `cleaned_masterfile.csv` and starts from a known-good state every time.

---

### 3.2 Why the `Geopy_backup_fallback/` folder exists

Nominatim (OpenStreetMap's free geocoding service) enforces a strict 1-request/second usage
policy and, under load, returns **HTTP 429 (rate limit exceeded)** or times out entirely on a
public, shared, unauthenticated server. Geocoding 1000+ addresses sequentially at this rate takes
20–30+ minutes — a long enough window that a network interruption, laptop sleep, or server-side
overload is a realistic risk, not an edge case. Losing 25 minutes of already-completed geocoding
work to one dropped connection would be a costly, avoidable failure mode.

The geocoding cell in `primary_analytics.ipynb` addresses this with:
1. **An in-memory cache (`geocode_cache` dict)** — if two different gym records happen to share
   the exact same address string, the second lookup is served from cache instead of hitting the
   API again, reducing both runtime and rate-limit pressure.
2. **A disk checkpoint every 20 rows** — the partially-completed dataframe (including all
   coordinates resolved so far) is written to `fitness_geocode_checkpoint.csv`. If the process
   crashes or is interrupted, re-running the cell **skips any row where `Latitude`/`Longitude`
   are already populated** (`if pd.notna(row["Latitude"]) ...: continue`), so a restart resumes
   exactly where it left off rather than re-geocoding from row zero.
3. **Exponential backoff specifically for 429 errors** — on `GeocoderQuotaExceeded`, the script
   waits `60 × (attempt + 1)` seconds (60s, then 120s, then 180s...) before retrying, giving the
   shared public server time to recover rather than hammering it immediately again, which would
   likely extend the rate-limit block.

---

## 4. Stage-by-Stage Technical Documentation

### 4.1 `sulekha_scraper.py` — Extraction Layer

**Why Playwright instead of `requests` + `BeautifulSoup` alone:** Earlier iterations of this
project attempted plain HTTP scraping and discovered that Sulekha's listing pages render their
"View More" pagination and profile-detail sections via client-side JavaScript — a
`requests.get()` call only ever sees the *first* page of results and none of the deeper contact
details. Playwright drives an actual headless/headed Chromium browser, so all JS-rendered content
is present in the DOM before extraction begins. BeautifulSoup is still used *within* Playwright's
rendered HTML for the actual parsing — Playwright handles rendering, BeautifulSoup handles
extraction, each tool doing the job it's suited for.

**Extraction is two-tiered, matching the site's own information architecture:**

| Tier | What it collects | How |
|---|---|---|
| **Listing-card tier** | Gym Name, Gym Address, Rating, Number of Reviews, Listing Description, Profile URL, Raw Listing Text | Parsed directly from the search-results page after all "View More" pages are loaded |
| **Profile-page tier** | Center Overview, Contact Person, Working Hours, Website Links, Social Media Links, Email Addresses, Phone Numbers | Each unique gym's individual profile page is opened in a **new browser tab**, scraped, and closed — this is the only place emails/phones/hours are published on Sulekha |

**Key engineering decisions, and why each one exists:**

- **Selector fallback chains** (`safe_bs4_text`, `safe_page_text` try a *list* of CSS selectors,
  not a single one) — Tailwind-CSS-based sites like Sulekha use auto-generated utility classes
  (`text-gray-600`, `font-bold`) rather than semantic class names, and these can shift between
  page template variants or A/B tests. A fallback chain (most-specific selector first,
  progressively more generic ones after) means a single selector going stale doesn't silently
  return `None` for every record — it falls through to the next-best match.
- **`get_listing_cards()` uses a length filter (`len(text) > 25`)** to discard false-positive
  matches — an empty or near-empty `<div>` that happens to match a card selector (e.g. a
  spacer/loading placeholder) gets excluded before it ever reaches the parsing logic.
- **`click_view_more_until_finished()` loops on the "View More" button** rather than assuming a
  fixed number of clicks, comparing card counts before/after each click and stopping once two
  consecutive clicks produce no new cards — this makes the scraper adaptive to however many
  listings actually exist for a given city/category, rather than hardcoding an assumed page count.
- **Randomized delays (`human_delay`) between every action**, a rotating `USER_AGENTS` pool, and
  a realistic browser context (`locale="en-IN"`, `timezone_id="Asia/Kolkata"`, real viewport
  size) — together these reduce the scraper's fingerprint distinctiveness, lowering (not
  eliminating) the chance of automated-traffic detection during a long scraping session.
- **`extract_emails()` / `extract_phone_numbers()` use regex over the full rendered page text**,
  not just structured `mailto:`/`tel:` links — many listings embed contact info as plain text
  inside a paragraph rather than a clickable link, so relying solely on `href` attributes would
  silently miss a large share of available contact data.
- **Duplicate-checking happens at two separate points** — once on listing cards (via a
  `(Name, Address, Profile URL)` composite key) *before* profile pages are opened, and once more
  on the final dataframe (`drop_duplicates()`) before saving. The first check saves significant
  runtime, since opening and scraping a duplicate's profile page wastes an entire request cycle
  for data you already have.

**Output:** one CSV per (city, category) combination, saved to
`Scraper_ETL/Metadata/{category}/sulekha_{city}_{category}_detailed.csv`, with columns:
`Gym Name, Gym Address, Rating, Number of Reviews, Listing Description, Profile URL,
Raw Listing Text, Source URL, Scraped On, Center Overview, Contact Person, Working Hours,
Center Website Links, Social Media Links, Email Addresses, Phone Numbers,
All Contact / External Links`.

---

### 4.2 `masterfile_colate.py` — Collation Layer

**Why a separate script instead of appending inside the scraper loop:** The scraper is designed
to be run per city/category combination (and is frequently re-run individually to retry a failed
or rate-limited combination). Collation is therefore treated as an independent, idempotent step —
it can be re-run at any time to rebuild the master file from whatever set of per-combination CSVs
currently exists on disk, without needing to know or care which scraping runs succeeded, failed,
or were re-tried.

**Mechanics:** imports the `Files` list (the full set of expected output file paths) directly from
`sulekha_scraper.py`, reads each with `encoding="utf-8-sig"` (matching the BOM-prefixed encoding
the scraper writes with, which prevents garbled characters in fields like `₹` price symbols or
non-ASCII business names), concatenates all of them with `pd.concat(..., sort=False)` (preserving
each file's original column order rather than alphabetizing), and writes the combined result to
`Data/raw_masterfile.csv`.

---

### 4.3 `primary_analytics.ipynb` — Cleaning, Filtering & Geocoding

This notebook is the **data-preparation layer** — its output (`Data/cleaned_masterfile.csv`) is
the single source of truth every downstream analysis reads from. Structured as sequential
notebook cells, each paired with a markdown explanation of *why* that specific method was chosen:

| Step | What it does | Why this specific approach |
|---|---|---|
| **Deduplication** | Drops exact `Profile URL` duplicates, then exact `(Name, Address)` duplicates | Profile URL is the site's own unique business identifier — the most reliable dedup key; the secondary name+address check catches re-registered listings under new URLs |
| **Irrelevant-record filtering** | Requires each record to match at least one term from a curated fitness-domain keyword vocabulary (drawn from Sulekha's own sub-category tags) across name + description + raw text; zero-match records are dropped | Positive-evidence filtering generalizes better than a hand-built exclusion blocklist — a music academy or wedding-planner listing simply won't contain fitness vocabulary, so it's filtered without needing to be explicitly named as "irrelevant" |
| **Row removal for missing Rating/Reviews** | Records with no `Rating` **and** no `Number of Reviews` at all are dropped outright (not imputed) | New/low-traffic listings with zero rating signal carry no usable quality information for the downstream rating-distribution and quality-hotspot analysis; imputing a fabricated value here would introduce false signal into every rating-based metric, so these rows are excluded rather than filled |
| **Area / Hub_location extraction** | `Area` (locality) parsed from `Gym Address` comma-segments; `Hub_location` (city) parsed from the last path segment of `Source URL` | `Source URL` is authoritative and never missing (it's the literal scrape-origin URL, city-tagged by Sulekha itself), making it far more reliable than free-text address parsing alone |
| **Multi-label category classification** | Each record checked against all 9 category keyword sets independently; a record can receive 1+ labels | A business genuinely can offer both Zumba and Pilates, or Karate and Kickboxing — forcing single-label classification would discard real information used later in the multi-label `explode()`-based category analysis |
| **Geocoding** | `Gym Address` + `Hub_location` sent to Nominatim via Geopy, with caching, checkpointing, and 429-aware exponential backoff (see §3 above) | Converts every address into `(Latitude, Longitude)`, the required input for all H3 hex-density and inter-centre-distance analysis in Stage 4 |

**Final output:** `Data/cleaned_masterfile.csv` — one row per unique, verified-relevant fitness
centre, with populated `Rating`, `Number of Reviews`, `Area`, `Hub_location`, `Categories`
(multi-label), `Latitude`, `Longitude`.

---

### 4.4 `Business_insights.ipynb` — Geospatial & Statistical Analysis

This notebook reads only `Data/cleaned_masterfile.csv` — it performs no cleaning itself, by
design (see §2's rationale for separating cleaning from analysis). Each business question from
the brief is answered in its own section, with three consistent layers: **the computation**,
a **statistical/mathematical intuition** markdown block, and where relevant an
**executive-summary narrative** for non-technical stakeholders.

| Section | Business question answered | Core method |
|---|---|---|
| Density mapping | Where are fitness centres geographically concentrated? | **Uber H3** hexagonal binning (uniform-area cells, resolution 8) + **Folium** choropleth/heatmap visualization |
| Top 5 localities | Which named localities have the most centres? | `groupby(Area, Hub_location).count()`, sorted descending |
| Opportunity gaps | Which areas show high demand but low supply? | Quantile-based demand-vs-supply matrix + spatial "whitespace" detection — low-density H3 cells directly adjacent (`h3.grid_disk`) to high-density cells |
| Saturation proxy | How crowded is competition within each locality? | **Haversine distance** computed pairwise between every centre in a locality, averaged — a small average distance indicates a saturated, tightly-packed market |
| Rating distribution | What does quality look like across the whole market? | Histogram + **skewness/kurtosis** (`scipy.stats`) to characterize distribution shape |
| Top-rated centres | Who are the best-in-class centres per category? | Filtered to a 50+ review confidence threshold before ranking, to exclude statistically unreliable low-sample ratings |
| Review–rating correlation | Does popularity predict quality, or are they independent? | Both **Pearson's r** (linear) and **Spearman's ρ** (rank/monotonic) computed together, since a purely linear correlation can miss a real but non-linear relationship |
| Quality hotspots | Which localities consistently earn strong reviews? | Locality-level mean rating, restricted to localities with a minimum centre count to avoid small-sample distortion |
| Category landscape | Which category is most common / highest-rated? | `explode()` on the multi-label `Categories` column so a dual-labeled centre correctly contributes to both categories' statistics |
| Category underrepresentation | Which category is under-served relative to population? | Category count normalized against approximate city-level population figures, to distinguish "genuinely rare" from "just proportionally smaller" |
| Executive summary | Same findings, stakeholder-facing | Plain-language narrative synthesis of every section above, free of statistical terminology |

---

## 5. Libraries Used — What Each One Does and Why It Was Chosen

| Library | Used in | Purpose | Why this library specifically |
|---|---|---|---|
| **playwright** | `sulekha_scraper.py` | Headless/headed browser automation to render JavaScript-driven pages | Sulekha's listing pagination and profile-detail sections are client-side rendered; a plain HTTP client (`requests`) never sees this content. Playwright drives a real Chromium instance so the DOM is fully populated before parsing. |
| **beautifulsoup4** | `sulekha_scraper.py` | HTML parsing and CSS-selector-based data extraction | Once Playwright has rendered the page, BS4 is the fastest, most ergonomic way to query and extract structured fields from the resulting HTML — no need to keep the browser session open for parsing logic. |
| **lxml** | `sulekha_scraper.py` (as BS4's parser backend) | Fast C-based HTML/XML parser | Substantially faster than Python's built-in `html.parser` for large rendered pages with hundreds of nested elements, which matters across dozens of scrape runs. |
| **pandas** | All stages | Tabular data manipulation, CSV I/O, groupby aggregation | The backbone data structure for every stage — from raw scrape output through cleaned analysis-ready data to every `groupby()`-based business metric. |
| **numpy** | Analysis notebooks | Numerical operations, array math | Underpins pandas internally and used directly for vectorized geodesic/statistical calculations where pandas alone isn't sufficient. |
| **geopy** | `primary_analytics.ipynb` | Free, keyless geocoding (address → lat/lon) via Nominatim; geodesic distance calculation | Nominatim (OpenStreetMap) requires no API key or billing account, unlike Google's Geocoding API — critical given this project's free-tier-only constraint. `geopy.distance.geodesic` also provides accurate great-circle distance calculations for the saturation-proxy analysis. |
| **h3** | `Business_insights.ipynb` | Uber's hexagonal hierarchical geospatial indexing | Converts scattered lat/lon points into uniform-area hexagonal bins, enabling true density comparison across the region — a raw point count in "Dwarka" (a huge area) isn't comparable to a point count in a small named market, but equal-area H3 hexes are. |
| **folium** | `Business_insights.ipynb` | Interactive Leaflet.js-based map rendering in notebook output | Purpose-built for exactly this use case — rendering an interactive, pannable/zoomable choropleth/heatmap directly inside a Jupyter notebook, which static plotting libraries (Matplotlib) cannot do. |
| **plotly / plotly.express** | Both notebooks | Interactive charts (bar, histogram, scatter, choropleth) | Chosen over static Matplotlib for most charts because Plotly's hover-tooltips let a reader inspect exact values per locality/category directly in the notebook — important for an exploratory, stakeholder-facing deliverable. |
| **matplotlib** | `Business_insights.ipynb` | Static statistical plots | Used selectively where a static, publication-style plot (e.g. a distribution plot with an overlaid statistical annotation) is clearer than an interactive one. |
| **seaborn** | `Business_insights.ipynb` | Statistical visualization built on Matplotlib | Provides higher-level, aesthetically consistent statistical plot types (e.g. distribution/box plots) with less boilerplate than raw Matplotlib. |
| **scipy** | `Business_insights.ipynb` | Statistical functions — `pearsonr`, `spearmanr`, `skew`, `kurtosis` | Provides the actual hypothesis-grade statistical test implementations used in the rating-distribution and review-correlation analyses, rather than hand-rolling these formulas. |
| **re** (stdlib) | All scraping/cleaning stages | Regex-based text extraction and cleaning | Used throughout for email/phone extraction, whitespace normalization, and keyword-pattern matching in category classification. |
| **random** (stdlib) | `sulekha_scraper.py` | Randomized delay/User-Agent selection | Introduces jitter into scraping behavior to reduce automated-traffic fingerprinting. |
| **time** (stdlib) | Scraper + geocoding | Rate-limit-compliant delays | Enforces both Sulekha's implicit scraping courtesy delay and Nominatim's explicit 1-request/second usage policy. |
| **datetime** (stdlib) | `sulekha_scraper.py` | Timestamps each scraped record (`Scraped On` column) | Preserves data recency/provenance for every record, useful for knowing how fresh a given listing's data is. |
| **urllib.parse** (stdlib) | `sulekha_scraper.py` | Resolves relative profile URLs (`urljoin`) into absolute URLs | Profile links on listing cards are relative paths; `urljoin` combines them with the known base URL to produce a directly fetchable absolute URL. |
| **ast** (stdlib) | `Business_insights.ipynb` | Safely parses the string-serialized `Categories` list back into a real Python list when reading from CSV | CSV storage flattens Python lists into string representations (e.g. `"['Yoga Centre', 'Pilates Studio']"`); `ast.literal_eval` reconstructs the actual list safely (unlike `eval`, which executes arbitrary code). |
| **warnings** (stdlib) | `Business_insights.ipynb` | Suppresses non-actionable library deprecation noise in notebook output | Keeps notebook output focused on analysis results rather than routine library version-compatibility warnings. |

---

## 6. How to Run the Pipeline

### 6.1 Environment setup

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium     # downloads the browser binary Playwright drives
```

### 6.2 Stage 1 — Scrape

```bash
python sulekha_scraper.py
```
Runs sequentially across all 5 cities × up to 8 category slugs. This is long-running (expect a
multi-hour session given per-record delays and per-profile-page navigation) and opens a visible
browser window by default (`HEADLESS = False`) — set `HEADLESS = True` in the config block for
unattended/server execution. Output lands in `Scraper_ETL/Metadata/{category}/`.

### 6.3 Stage 2 — Collate

```bash
python masterfile_colate.py
```
Produces `Data/raw_masterfile.csv` from whatever per-combination CSVs currently exist on disk.

### 6.4 Stage 3 — Clean & Geocode

Open and run all cells in `primary_analytics.ipynb` top to bottom. The geocoding cell is the
long pole here (20–30+ minutes for 1000+ records at Nominatim's rate limit) and checkpoints every
20 rows to `Geopy_backup_fallback/` — safe to interrupt and re-run without losing progress.
Produces `Data/cleaned_masterfile.csv`.

### 6.5 Stage 4 — Analyze

Open and run all cells in `Business_insights.ipynb` top to bottom. Reads directly from
`Data/cleaned_masterfile.csv` — no live scraping or geocoding required at this stage, so this
notebook re-runs quickly and deterministically.

`IMPORTANT NOTE` Folium based Geospatial map & visualisation would not be able to render the `HTML` map overlay,
unless Notebook is trusted at user end. 

`Enable Workspace : Trust Notebook` in `VS Code`
Go to Workspaces > Manage Workspaces > Trust this folder > Trust this notebook 

---

## 7. Known Limitations & Honest Caveats

- **Single data source.** All records originate from Sulekha only — cross-validating against a
  second directory (Justdial, Google Places, etc.) would strengthen confidence in coverage
  completeness, but was out of scope for this pipeline as built.
- **Keyword-based category classification and irrelevance filtering are not perfect.** A
  personal-trainer bio that never uses any listed keyword could be mis-filtered as irrelevant,
  and category boundaries between adjacent disciplines (e.g. general "fitness" vs. "CrossFit")
  rely on keyword presence, Bag of Words foundation using Natural Language Processing from Description corpus, not verified business-registration data.
- **"Underrepresentation relative to population" uses illustrative, approximate city-level
  population figures**, not a verified per-locality demographic dataset — flagged explicitly in
  the relevant notebook cell as a proxy, not ground truth.
- **Geocoding accuracy depends on Nominatim's address-matching quality**, which varies for
  informally-formatted or incomplete Indian addresses; a small percentage of records may have
  approximate rather than precise coordinates, or fail to geocode at all.
- **Phone numbers and emails are scraped from unstructured page text via regex**, which can
  occasionally capture false positives (e.g. a PIN code misread as a phone fragment) — these
  fields should be spot-checked before being used for direct business outreach.