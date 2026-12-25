# DataMind UI — design rules

Every UI change in `frontend/` follows these rules. If a change needs to break one,
change this file first and say why.

## Audit that led to these rules (December 2026)

The previous "ledger" theme looked like a costume, not a tool: rubber stamps, tally
marks, torn-receipt edges and ruled paper were decoration with no meaning. It showed only
10 result rows with no export, had no view of the database schema, showed a hard-coded
"connected" badge, used chat bubbles for what is really a question-and-report flow, and
kept the whole UI in one 650-line `page.js`.

## 1. Typography

| Role | Font | Used for |
|---|---|---|
| Display | **Archivo** (variable `wght` 100–900, `wdth` 62–125) | Wordmark, headings, big figures |
| Body | **Hanken Grotesk** (variable `wght` 100–900) | All interface text and prose |
| Mono | **IBM Plex Mono** (400, 500, 600) | SQL, table and column identifiers |

- Loaded with `next/font` in `app/layout.js` as `--ff-display`, `--ff-body`, `--ff-mono`,
  with `adjustFontFallback: false` (the generated fallback is Arial-based).
- **Banned:** Inter, Roboto, Open Sans, Arial, Helvetica, `system-ui`, Space Grotesk.
- Numbers in tables and metrics use `font-variant-numeric: tabular-nums`.

**Type scale** (CSS variables in `globals.css`). Steps jump by about 3×:

| Token | Size | Use |
|---|---|---|
| `--text-xs` | 12px | Labels, metadata, table headers |
| `--text-sm` | 14px | Dense UI: sidebar, tables, buttons |
| `--text-md` | 16px | Body text, questions |
| `--text-xl` | 40px | Page headline, metric figures |
| `--text-hero` | 120px | One hero figure per screen at most |

**Weights:** 200 for big figures, 400 body, 600 emphasis and buttons, 800 headings and
wordmark. Never a 1–2px size difference between two adjacent elements to show hierarchy.
Use weight or colour instead.

## 2. Colour

**One dominant, one accent.** Everything else is neutral, derived from the dominant navy.

| Token | Light | Dark | Use |
|---|---|---|---|
| `--brand` (dominant) | `#14233f` navy | `#0a1324` | Sidebar, logo mark, code surface |
| `--accent` | `#c2410c` burnt orange | `#f26b2d` | Focus ring, links, active marks, accent text |

- Neutrals (`--bg`, `--surface`, `--surface-2`, `--border`, `--border-strong`, `--fg`,
  `--fg-2`, `--fg-3`) are navy-tinted greys. Never pure `#000` or `#fff` text on a coloured
  surface.
- Accent variants, all the same orange: `--accent-solid` (button fill; stays `#c2410c` in dark
  mode so its text keeps AA contrast), `--accent-hover`, `--accent-soft` (selection, tints),
  `--accent-on-brand` (accent text on the navy sidebar) and `--on-accent` (text on an accent
  fill).
- Navy variants for the sidebar: `--brand-2` (hover/active row), `--brand-fg`, `--brand-fg-2`,
  `--brand-line`.
- **Meaning colours** are exempt, used only for their meaning: `--success` (connected,
  query ran) and `--danger` (blocked, failed). SQL syntax colours are exempt inside code.
- **Banned:** purple or indigo gradients, gradients on text, more than one accent.
- Every colour is a token with a light and a dark value. Dark mode follows
  `prefers-color-scheme`; there is no separate toggle to keep in sync.

## 3. Spacing, shape, depth

- **8px rhythm:** `--space-1` 4px (fine adjustments only), `--space-2` 8, `--space-3` 16,
  `--space-4` 24, `--space-5` 32, `--space-6` 48, `--space-7` 64.
- **Radius:** 6px for controls (`--radius-sm`), 10px for panels (`--radius-md`).
  No pill shapes except the status dot.
- **Depth:** borders first. One shadow token, `--shadow-float`, only for things that
  float (the composer). No faint shadow on every card.

## 4. Layout

- Content is **left-aligned** inside a centred column (`max-width: 880px`).
  No centred-everything hero.
- An answer reads like a short report: the question as a heading, then the summary,
  the result table, and the SQL in a collapsible panel.
- Data goes in **tables**, not cards. No row of three rounded cards.
- The sidebar holds history, the live database schema, and nothing decorative.

## 5. Components to reuse

Use these before writing new markup. Styles live in `app/components/ui.module.css`.

| Component | Path | Purpose |
|---|---|---|
| `Sidebar` | `app/components/Sidebar.js` | History list + schema browser |
| `EmptyState` | `app/components/EmptyState.js` | First screen: headline, suggestions, database summary |
| `Exchange` | `app/components/Exchange.js` | One question and its answer, plus the loading state |
| `ResultTable` | `app/components/ResultTable.js` | Scrollable result grid with copy/download CSV |
| `SqlPanel` | `app/components/SqlPanel.js` | Collapsible, highlighted SQL with copy |
| `TracePanel` | `app/components/TracePanel.js` | Collapsible "How CHESS answered": keywords, stored values, chosen columns, SQL attempts, time per step (same frame as `SqlPanel`, steps in a table) |
| `Composer` | `app/components/Composer.js` | Question input, CSV upload, send, CHESS / Classic switch |
| `Icon` | `app/components/icons.js` | The only icon set (Lucide paths, 1.75 stroke) |
| `highlightSQL` | `app/lib/sql.js` | One-pass, HTML-escaped SQL highlighting |
| `toCSV`, `toTSV`, `downloadCSV` | `app/lib/csv.js` | CSV download and spreadsheet-ready copy of a result |
| `cx`, `formatNumber`, `formatTime`, `splitUpload` | `app/lib/format.js` | Class joining, number/time formatting, upload titles |

**Data the UI shows comes from the API, never hard-coded:** the connection chip, the schema
list, the row counts and the "row cap" text all come from `GET /schema-overview`
(`backend/database/schema_extractor.py`). If it fails, the UI says so instead of showing a
"connected" badge. The default pipeline and the list of pipelines come from the same call
(`PIPELINE` in `backend/.env`); each answer names the pipeline that produced it, and the
CHESS panel shows only the trace the API returned.

**Result tables** show every row the API returned (scrolling, sticky header), sort by any
column, right-align numbers, and keep the exact value in the cell tooltip and the CSV.

## 6. Motion

- 150–200ms ease-out for hovers and new content; nothing bounces.
- The only looping animation is the loading bar while a question is running.
- Everything respects `prefers-reduced-motion`.

## 7. Accessibility

- Visible focus: 2px `--accent` outline on `:focus-visible`.
- Icon-only buttons have an `aria-label`.
- Text meets WCAG AA contrast in both themes.
