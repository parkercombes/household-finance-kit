# Design brief — household-finance-kit (hfk)

Status: **v0.1, approved design baseline.** This is the source of truth the other
docs (README, ARCHITECTURE, ROADMAP, DECISIONS, EXTENSIONS, TILLER-SCHEMA, PRIVACY)
are derived from. If a doc and this brief disagree, fix the doc, or change this brief
deliberately and record why in `DECISIONS.md`.

Unofficial: this project is **not affiliated with, endorsed by, or sponsored by Tiller**.
"Tiller" is a trademark of its owner; we only read the spreadsheet a user already owns.

## 1. What it is

An open-source (MIT) Python toolkit that reads a user's **Tiller** spreadsheet
(`Transactions`, `Categories`, `Balance History`) **read-only** and produces budgeting
analysis: monthly scorecard (plan vs actual), category targets, balances and net worth,
annual renewals / sinking fund, and (as extensions) two-person settle-up and retirement
income-vs-need modelling.

- **Requires Tiller** as its only data source. It stands on its own otherwise: no other
  spreadsheet, macro, or service is needed. Its only other inputs are small YAML files the
  user owns (`household.yaml`, `declarations.yaml`) and an `HFK Plan` sheet the user adds
  to their own workbook for the budget plan (ADR-0015).
- **Never writes to the Tiller workbook.** It produces output files and reports.
- Package name `hfk`, CLI `hfk`, Python >= 3.10, dependencies: `openpyxl`, `PyYAML`;
  dev: `pytest`, `ruff`.
- Audience: a single person (e.g. someone on their first budget), a couple, or a
  family sharing the tool, each with their own private data. Documentation must be
  readable by a non-programmer and by an LLM agent resuming the work cold.

## 2. Principles

1. **Public toolkit, private instances.** The toolkit repo contains zero real financial
   data and zero personal facts. Every user's data and judgement calls live in their own
   private "instance" repo/directory.
2. **Tiller is read-only.** Open workbooks with `openpyxl.load_workbook(path,
   read_only=True, data_only=True)`. Never call `save`. (openpyxl strips Tiller's charts
   and VBA on save.) A Claude Code PreToolUse hook ships to enforce this for agents.
3. **Fail loudly, never default silently.** Configuration is schema-validated; a missing
   required key is an error. Sections belong to the feature that needs them and are
   optional otherwise. Judgement calls are recorded as data with a written reason.
4. **Plausible-but-wrong is the enemy.** Failures here look like believable numbers, not
   errors. So: flag, don't auto-fix; on conflicting constraints stop and report; cents are
   canonical (<= 1 cent tolerance); never settle up or project a month that has not
   ended; never delete a plan line because its category looks empty; a stale tax table or
   undeclared closed account is an error, not a guess.
5. **Mechanics, not advice.** The tool models arithmetic. It never recommends financial
   products or strategies. Docs and output say so wherever projections appear.
6. **Layers only know the layer below.** See section 4.
7. **Everything is testable without real data.** A synthetic-Tiller-workbook generator
   ships in the toolkit; tests, demos and onboarding use it.

## 3. Repos and layout

Two kinds of repo, strictly separated:

- **Toolkit (this repo, public).** Code, docs, example configs, synthetic data generator.
- **Instance (one per person/household, private).** Created by `hfk init <dir>`, an interview that reads the household's workbook and writes the config. It is a folder; git is opt-in (`hfk init --git`):

```
my-finances/               # private folder (git optional)
  household.yaml           # people, files, account ownership (tracked in git; contains no balances)
  declarations.yaml        # judgement calls: buckets, overrides, splits, targets
                           # the budget plan is the HFK Plan sheet in the workbook (ADR-0015)
  shared-items/            # settle-up extension: YYYY-MM.yaml off-ledger shared items
  retirement.yaml          # retirement extension input
  data/                    # GITIGNORED: Tiller workbook(s), statements, snapshots
  out/                     # GITIGNORED: generated reports
  Open HFK.command         # double-click launcher (macOS, Linux): runs `hfk open --home <this folder>`
  Open HFK.bat             # the same launcher for Windows
  .claude/settings.json    # tiller read-only hook wiring
  .gitignore               # blocks *.xlsx *.xlsm *.csv *.pdf *.tsv data/ out/
```

The toolkit never reads its own directory for user data. The instance is located by
`--home <dir>` or the `HFK_HOME` environment variable (default: current directory).

Toolkit repo layout:

```
household-finance-kit/
  README.md  AGENTS.md  CLAUDE.md  CONTRIBUTING.md  LICENSE  CHANGELOG.md
  pyproject.toml  .gitignore
  docs/            ARCHITECTURE ROADMAP DECISIONS EXTENSIONS TILLER-SCHEMA PRIVACY DESIGN-BRIEF
  src/hfk/         package (reader, ledger, config, engine, ext, cli, render)
  examples/        household.example.yaml declarations.example.yaml instance/ (plan as a table)
  src/hfk/profiles/  shipped presets (package data): simple.yaml  four-bucket.yaml  fifty-thirty-twenty.yaml
  profiles/        documented copy of the presets: simple.yaml  four-bucket.yaml  fifty-thirty-twenty.yaml
  tests/           pytest suite using the synthetic fixture only
  scripts/         privacy_scan.py  (CI + pre-commit)
  hooks/           tiller_guard.py  (Claude Code PreToolUse hook)
  .github/workflows/ci.yml
```

## 4. Layers

1. **Source adapter** (`hfk.source`). The only code that knows Tiller. Reads by **header
   name, never column position**. v1: an exported/downloaded `.xlsx`/`.xlsm` file, always
   read-only. A Google Sheets household downloads its workbook too: there is no Sheets
   adapter and hfk never signs in to Google (ADR-0019). Output is a normalized `Ledger`.
2. **Ledger** (`hfk.ledger`). Frozen dataclasses: `Transaction`, `Category`, `Account`,
   `BalanceRow`, and `Ledger` (collections + helpers). Amounts are `Decimal`. No Tiller
   specifics leak above this layer.
3. **Config** (`hfk.config`). Loads and validates `household.yaml`, `declarations.yaml`,
   and the `HFK Plan` sheet's rows handed over by the source adapter. Errors name the file, key path and fix, or the sheet, row, column and
   fix. Sections are optional unless a loaded feature requires them.
4. **Engine** (`hfk.engine`). Pure functions over `Ledger` + config: ownership/share
   allocation, bucket mapping, monthly scorecard, plan-vs-actual, category targets,
   balances/net worth, renewals and sinking fund, `doctor` checks.
5. **Extensions** (`hfk.ext`). Plugins discovered by Python entry points
   (`hfk.extensions`). Each declares a config section + schema, required ledger fields,
   CLI subcommands, and optional report sections. Settle-up and retirement are the first.
6. **Presentation** (`hfk.cli`, `hfk.render`). CLI first; renderers: text, CSV, HTML.
   A local web front door (127.0.0.1 only) is `hfk serve` (M5-10); its reports are
   read-only. `hfk setup` (M5-20, ADR-0022) makes the default `HFK` folder, and its setup
   page (M5-21) asks the interview's questions as a form. Double-click installers (M5-22)
   are attached to the 0.1.0 release but not yet run on macOS or Windows. Planned
   (M5-23): a quickstart built on them.

Rule: a layer imports only from layers below it. Extensions may import engine, ledger,
config; never the reverse.

## 5. Tiller input (see docs/TILLER-SCHEMA.md)

Sheets used (header names verified against a real Tiller workbook):

- `Transactions`: `Date, Description, Category, Amount, Account, Account #, Institution,
  Month, Week, Transaction ID, Account ID, Check Number, Full Description, Date Added,
  Category Hint, Categorized Date`. Required by hfk: `Date, Description, Category, Amount,
  Account`. Optional: `Transaction ID, Account ID, Institution, Full Description`.
- `Categories`: `Category, Group, Type, Hide From Reports`, then monthly columns. `Type`
  is one of `Expense | Income | Transfer`.
- `Balance History`: `Date, Time, Account, Account #, Account ID, Balance ID, Institution,
  Balance, Month, Week, Type, Class, Account Status, Date Added`.
- `Accounts` (optional).
- `HFK Plan` (optional, user-added, M5-08): the plan as a sheet the user adds
  to their own workbook; `hfk` reads it read-only, by header name like every other
  sheet. See section 6 and docs/TILLER-SCHEMA.md.

Amount sign: expenses negative, income positive (Tiller convention). Workbooks may be
named `Tiller Finance v5.xlsm` (version bumps; newest `vN` in `data/` wins; glob
configurable), and a Google Sheets download is named after its owner, then
`Tiller Spreadsheet - <created date>.xlsx`; `hfk init` recognises both. Lock files `~$*` are ignored. Extra columns are tolerated (Tiller adds
them over time); missing required columns are a loud error naming the sheet and column.

## 6. Configuration

### household.yaml
```yaml
schema_version: 1
people:
  - {slug: alex, name: Alex}
  - {slug: sam, name: Sam}          # omit for a single-person household
files:
  tiller_glob: "Tiller*.xls*"
history_start: 2025-01-01           # nothing earlier is ever analysed (optional but encouraged)
accounts:
  "Alex Checking": {owner: alex}
  "Joint Card":    {shared: {alex: 0.5, sam: 0.5}}   # weights sum to 1.0
  "Sam Checking":  {owner: sam}
  "Savings":       {owner: alex, kind: savings}
  "House":         {shared: {alex: 0.5, sam: 0.5}, unsynced: true}   # hand-typed house value, not synced by Tiller
  "Old Card":      {owner: sam, closed: 2025-06-30, note: "replaced by the Joint Card"}   # ADR-0014
# no plan key: the plan is always the HFK Plan sheet (ADR-0015); a plan: key is an error
extensions: [settle_up, retirement]  # opt-in
```
**Ownership model.** Every account is either `owner: <slug>` or `shared: {slug: weight}`.
An owner's *share* of a transaction is `amount * weight`. This one rule covers a solo
user, a 50/50 couple, an income-proportional 60/40 split, and housemates. (Settle-up is
limited to exactly two people; the ownership model itself is N-person.) A closed account
keeps its entry and its weights and adds `closed: YYYY-MM-DD`: its transactions still score,
balances and net worth stop at that date, and a transaction dated after it is a `doctor`
error (ADR-0014). Account weights
are only the default: `sharing` rules in `declarations.yaml` override them per transaction.
One engine function computes shares from both, and every core report and every extension
reads shares from it (ADR-0009).

### declarations.yaml (every judgement call, each with a `reason`)
```yaml
schema_version: 1
buckets:                       # or `profile: four-bucket` to import a preset
  - {name: Fixed Essential,        essential: true,  fixed: true}
  - {name: Variable Essential,     essential: true,  fixed: false}
  - {name: Fixed Discretionary,    essential: false, fixed: true}
  - {name: Variable Discretionary, essential: false, fixed: false}
mapping_source: tiller_group   # tiller_group (default) | explicit
groups:                        # tiller_group: every expense Group in the ledger -> bucket
  Housing: Fixed Essential
  Food: Variable Essential
  Transportation: Variable Essential
  Subscriptions: Fixed Discretionary
# categories: {Rent: Fixed Essential, ...}   # explicit: every expense category -> bucket
non_spend_groups: [Income, Transfers]      # extra to Tiller Type Income/Transfer
overrides:                     # category -> bucket, an exception to its group's bucket
  "Utilities": {bucket: Variable Essential, reason: "varies by season; rest of Housing is fixed"}
splits:                        # categories straddling two buckets
  "Fuel": {weights: {Variable Essential: 0.5, Variable Discretionary: 0.5}, reason: "..."}
sharing:                       # per-transaction share overrides; account weights are the default
  - match: {account: "Alex Checking", description: "City Utilities*"}
    weights: {alex: 0.5, sam: 0.5}
    reason: "joint bill paid from Alex's account"
  - match: {category: "Sam Only"}
    weights: {sam: 1.0}
    reason: "charges Sam keeps whole on the joint card"
```
Closed accounts are not declared here: closure is `closed: YYYY-MM-DD` (plus an optional
`note`) on the account's `household.yaml` entry, which keeps its ownership (ADR-0014). A
`closed_accounts` key in `declarations.yaml` is an error whose fix names the move.
**Bucket model.** Buckets are defined by attributes (`essential`, `fixed`), not hard-coded
names. Engine behaviour keys off attributes: fixed buckets are checked against the plan
with tight tolerance; variable buckets are *paced* mid-month (rent landing on day 2 must
not read 100% spent); essential/discretionary drives "what could be cut" views. Users may
rename buckets or use a different scheme (e.g. Needs/Wants/Savings).

**Adoption levels.** Level 0: only Tiller `Type` and `Group` (spend by category/group).
Level 1: two buckets (essential/discretionary). Level 2: four buckets. Presets ship as
package data in `hfk/profiles/` and are mirrored in `profiles/`. Mapping source defaults to Tiller's `Group` column so Tiller remains the
place users edit their taxonomy; `overrides`/`splits` layer on top.

**Mapping.** Bucket names and Tiller group names are different vocabularies, so the map
between them is always declared, never inferred from matching strings (ADR-0011). With
`tiller_group`, `groups` maps every expense group present in the ledger to a bucket and a
category inherits its group's bucket. With `explicit`, `categories` maps every expense
category directly and `groups` is ignored. A category resolves in this order: `splits`,
then `overrides`, then the group or category map; a category in both `splits` and
`overrides` is a conflict. Groups in `non_spend_groups` and categories whose Tiller `Type`
is Income or Transfer are excluded from spend and need no mapping. Profiles supply bucket
definitions only; the map is household-specific.

**Orphans.** Renaming a Tiller category leaves history under the old name. `hfk doctor`
fails on any category with no bucket mapping, or any expense group with no `groups` entry
under `tiller_group`, names it, and prints the fix. Never silently remapped.

**Sharing rules.** A rule matches on any combination of `account` (exact), `description`
(case-insensitive glob), and `category` (exact); every key given must match. Its `weights`
sum to 1.0 and replace the account weights for that transaction. Rules are not ordered and
never merged: if two rules with different weights match one transaction, `hfk doctor`
reports the conflict and analysis stops. Because the scorecard, the categories view, and
settle-up all read shares from the same function, a joint bill paid from one person's
account lands on both people everywhere, not only in settle-up.

### Plan lines (the `HFK Plan` sheet)

The plan lives only in the `HFK Plan` sheet (ADR-0015). Each row is one plan line: one
person's share of one budget item (ADR-0010). Column names are in the next section;
the rules are:

- `Bucket` must name a declared bucket from `buckets` or the imported profile. The column
  is `Bucket`, not `Type`, because `Type` already means Expense/Income/Transfer in Tiller.
- Rows are dated. A row applies to month M when `Effective From <= M <= Effective Until`
  (months as `YYYY-MM`, inclusive; `Effective Until` optional). Every row carries its own
  `Effective From`; there is no plan-level default. A report for a past month uses the
  rows effective in that month, never today's plan. To change an amount, end the old row
  and add a new one.
- Optional `Categories` ties a row to Tiller categories for `hfk categories`. For one
  person, a category may appear on at most one row effective in a given month, and each
  listed category must map to the row's `Bucket`; either violation is a `doctor` conflict.
  Rows without `Categories` count only in the bucket total.
- `Paced` marks a variable row for mid-month pacing.
- `Annual Bill` is the owner's share of an annual renewal; `Monthly` must equal
  `Annual Bill / 12` (validated).

Example rows (the full example plan is the table in `examples/instance/README.md`):

| Description | Who | Bucket | Monthly | Categories | Paced | Effective From | Effective Until | Annual Bill | Annual Full | Account | Due Month | Due Day |
|---|---|---|---:|---|---|---|---|---:|---:|---|---:|---:|
| Streaming | alex | Fixed Discretionary | 15.99 | Streaming | | 2025-01 | | | | | | |
| Groceries | alex | Variable Essential | 250.00 | Groceries | yes | 2025-01 | 2025-06 | | | | | |
| Groceries | alex | Variable Essential | 275.00 | Groceries | yes | 2025-07 | | | | | | |
| Domain renewal | alex | Fixed Discretionary | 1.67 | | | 2025-01 | | 20.00 | 20.00 | Alex Card | 7 | 6 |

`hfk plan check` validates the sheet against `declarations.yaml` and names each problem.
`hfk plan edit` (M10) is superseded by the `HFK Plan` tab (ADR-0013).

### HFK Plan tab (M5-08)

The `HFK Plan` tab is an optional sheet the user adds to their own Tiller workbook
(Google Sheets or Excel). Tiller does not create it; it travels with the downloaded
workbook like any other sheet. hfk reads it through the same read-only loader as every
other sheet (`openpyxl.load_workbook(path, read_only=True, data_only=True)`), by header
name and never by column position, and hfk never writes it. The only writer of such a
tab is `hfk dev fixture --plan-tab` (M5-08), which writes the synthetic
fixture workbook, never a user's workbook.

Row 1 holds the headers. Each later row is one plan line — one person's share of one
budget item, with the rules in the previous section (ADR-0010). Rows
whose cells are all blank are skipped; row order is the plan's line order. Extra
columns are tolerated. A missing required column is the existing loud error shape with
`sheet=HFK Plan`; a bad cell is an error naming sheet, row, column, and fix.

| Header | Former plan.yaml key | Required | Value |
|---|---|---:|---|
| `Description` | `desc` | Yes | Free text. |
| `Who` | `who` | Yes | A person slug from `household.yaml`. |
| `Bucket` | `bucket` | Yes | A declared bucket name (declarations or the imported profile). |
| `Monthly` | `monthly` | Yes | Dollars and cents, read as an exact decimal, never a float. |
| `Categories` | `categories` | No | Tiller category names separated by `;`, surrounding spaces trimmed, blank means no categories. |
| `Paced` | `paced` | No | `yes` or `no` (case-insensitive); blank means `no`; any other value is an error. |
| `Effective From` | `effective_from` | Yes | `YYYY-MM` text or a date cell, of which the month is used. A tab has no plan-level default month, so every row carries its own. |
| `Effective Until` | `effective_until` | No | `YYYY-MM` inclusive; blank means open-ended. |
| `Annual Bill` | `annual_bill` | No | Dollars; when present, `Monthly` must equal `Annual Bill` divided by 12, within one cent. |
| `Annual Full` | `annual_full` | No | Dollars. |
| `Account` | `account` | No | An account name from `household.yaml`. |
| `Due Month` | `due: {month, day}` | No | Integer 1-12; `Due Month` and `Due Day` are both present or both blank. |
| `Due Day` | `due: {month, day}` | No | Integer 1-31; both present or both blank. |

The sheet is the only plan source (ADR-0015, implemented in M5-18):

- A `plan.yaml` in the instance is an error naming the file, with the fix: convert it with
  `hfk plan to-sheet`, paste the rows into the sheet, then delete it.
- A `plan:` key in `household.yaml` is an unknown-key error.
- hfk never writes the workbook, so lines reach the sheet by paste or import. When the
  workbook has no sheet yet, the `hfk init` interview writes starter lines to
  `out/hfk-plan-starter.csv`; the one-time `hfk plan to-sheet` converts an existing
  `plan.yaml` to the same CSV.
- When the workbook already has the sheet, the interview reads it and asks about each
  category the sheet puts outside its group's bucket, writing each one kept as an
  override with a reason (ADR-0021).
- `hfk doctor` reports a plan line that names a category in no sheet, which is often a
  typo.
- `hfk plan check` validates the sheet, and every plan command needs the workbook.
- `hfk dev fixture` writes the example plan into the synthetic workbook's sheet by default
  (`--no-plan-tab` leaves it out).

To change an amount, end the old row with `Effective Until` and add a new row — the
same append-and-end rule ADR-0010 set; `hfk doctor` reports overlapping
lines. The sheet is ADR-0013, implemented in M5-08; the single source is ADR-0015.

## 7. Engine capabilities (core)

- `hfk scorecard --month YYYY-MM` — actual vs plan per bucket, owner's share only.
- `hfk categories --month YYYY-MM` — plan lines with `categories` vs actual, paced where
  declared.
- `hfk balances`, `hfk networth` — position from `Balance History`; null amounts allowed
  and reported as gaps, never as zero; declared unsynced accounts carry their own dates.
- `hfk renewals` — annual obligations by month, sinking-fund adequacy.
- `hfk rebaseline` — proposes new targets from history, flags lumpy/spiky categories.
- `hfk doctor` — config validation, unmapped categories, closed-account liveness, stale
  data, history_start clamps, and a closing readiness section for new users (required
  sheets, finished months since `history_start`, unmapped expense categories, plan loads),
  each with a plain-language fix; readiness never changes the exit code.
- `hfk serve` — the reports as a local read-only web page bound to `127.0.0.1` only, with a
  month picker and a Regenerate action that re-reads the workbook and saves pages under
  `out/`. `hfk open` starts it on a free port and opens the browser; the instance's
  `Open HFK.command` and `Open HFK.bat` launchers run `hfk open` on their own folder. On a
  folder with no `household.yaml` it serves the setup page (M5-21, ADR-0022), which writes
  the settings files once, through the `hfk init` interview code; any page may copy a
  workbook download into `data/`. Every address starts with a per-run token, and the two
  writes are POSTs with an exact `Origin` match and a size limit. The workbook itself is
  never written.
- `hfk init`, `hfk plan check`, `hfk plan to-sheet` (one-time `plan.yaml` conversion),
  `hfk dev fixture` (generate synthetic Tiller workbook).
- Hard invariant: any analysis window is clamped to `history_start`.

## 8. Extensions (see docs/EXTENSIONS.md)

Entry-point group `hfk.extensions`. An extension object provides: `name`, `version`,
`config_section` + `schema`, `requires` (ledger fields / other extensions), `commands()`
returning CLI subcommands, `report_sections()` optional, and a `doctor()` hook. Extensions
live in separate packages (public or private). Core never imports an extension.

### 8a. settle_up (two people maximum)
Computes the monthly settle-up statement that a household would otherwise build by hand
in a spreadsheet tab with macros. `hfk settle YYYY-MM` outputs category totals of the
shared account(s), per-person paid vs owed, and the net transfer, as text/CSV/HTML.
- Exactly two people. Weighted split (default 50/50). Anything larger is out of scope and
  documented as open for others.
- **On-ledger shares** come from the core share function (account weights plus the
  `sharing` rules in `declarations.yaml`, section 6). Settle-up declares no sharing rules
  of its own, so its numbers agree with the scorecard by construction.
- **Shared items** (off-ledger): costs not in Tiller (a partner's untracked card, a
  utility paid elsewhere) go in `shared-items/YYYY-MM.yaml` with label, amount, paid_by,
  weights, bucket. Validated, tracked in the private instance, works for Sheets users.
- Never settles an unfinished month. Never writes to Tiller; a paste-ready block can be
  emitted for users who keep a settle-up tab.
- A migration note: users with a hand-built tab can regression-test the new computation
  against their historical tabs to the cent.

### 8b. retirement (income vs need; NOT advice)
A generic income-vs-need model, input `retirement.yaml` (no Excel dependency):
- **People**: birth year-month, retire year.
- **Income streams** (typed list): `social_security` (amount per claim age), `pension`,
  `account_drawdown`, `other`; each with start, end, amount, COLA.
- **Expenses**: itemized monthly budget in today's dollars with inflation; baseline may
  be seeded from the user's own plan spend.
- **Money frame**: all figures are real (today's) dollars; see ADR-0008 in `DECISIONS.md`.
- **Rules carried over**: the claim-age scenarios are mutually exclusive "retire at that
  age" alternatives, not a timeline; income is flat for life after retirement unless a
  stream declares COLA; planning in today's dollars.
- **Output**: calendar-year track and income-vs-need gap; per-person and household.
- **Pluggable tax**: federal brackets, standard deduction, and Social Security
  taxability rule shipped as **versioned data files tagged with a tax year**. The tool
  fails loudly when the data's tax year is older than a configurable staleness limit.
  State tax is a separate small module (e.g. none / flat / bracket).
- **Not in scope**: Monte Carlo, optimisation, Roth conversion strategy, advice.
- Employer-specific add-ons (e.g. a national civil-service pension schedule) and
  home-purchase modelling are separate extensions, expected to live in private repos or
  community packages.

## 9. Public safety

- Fresh git history; no commit ever contains real data. The toolkit's own `.gitignore`
  blocks `*.xlsx *.xlsm *.xls *.csv *.tsv *.pdf *.numbers`, `data/`, `out/`, and any
  `household.yaml`, `declarations.yaml`, and a retired `plan.yaml` outside `examples/`.
- `scripts/privacy_scan.py` (CI + optional pre-commit): fails on staged workbook/CSV/PDF
  files; account-number patterns (`xxxx\d{4}`, `\b\d{9,}\b`); email addresses (except an
  allowlist like `noreply@`); and every term in a **local, gitignored denylist file**
  (`.privacy-denylist`) so personal names never need to appear in the public repo.
- Examples use obviously fictional names (Alex, Sam, "Example Bank") and round numbers.
- Instances get a pre-commit hook blocking workbooks/CSVs.

## 10. Documentation conventions (for humans and LLMs)

- `README.md`: what it is, who it's for, quickstart using the synthetic fixture, links.
- `AGENTS.md`: the LLM entry point: start-here reading order, hard rules (the principles
  above), how to run tests/lint/privacy scan, how to pick up the next roadmap item, how
  to update docs. `CLAUDE.md` is a one-line pointer to `AGENTS.md`.
- `ROADMAP.md`: every item has an ID (`M3-02`), status (`todo|doing|done|blocked`),
  dependencies, and **acceptance criteria that are executable** (a command and expected
  result). A "Start here when resuming" block lists the next item.
- `DECISIONS.md`: numbered ADRs (context, decision, consequences, date, status).
- Each doc carries `Last verified: YYYY-MM-DD` and the commands it describes must work.
- Never put a real person's name, balance, account number or employer in any doc.

## 11. Milestones (summary; ROADMAP.md holds the detail)

- **M0 Foundations** — design brief, docs, repo skeleton, CI + privacy scan, hook.
- **M1 Reader + fixture** — Tiller source adapter, Ledger types, synthetic workbook generator.
- **M2 Config + doctor** — household/declarations/plan loading, validation, `hfk doctor`.
- **M3 Ownership + buckets + scorecard** — shares, bucket mapping, monthly scorecard.
- **M4 Targets, balances, renewals** — category targets (paced), balances/net worth,
  renewals/sinking fund, rebaseline, `plan check`.
- **M5 Instance, front door, and non-programmer UX** — `hfk init` as an interview, hook wiring,
  text/CSV/HTML renderers, the read-only `HFK Plan` workbook tab, `hfk serve` and `hfk open`
  on `127.0.0.1`, double-click launchers, one-line install, usability test, README rewrite.
- **M6 Extension API** — entry-point discovery, config-section hooks, doctor hooks.
- **M7 settle_up extension** (two people).
- **M8 retirement extension** — R1 schema; R2 income streams; R3 expenses; R4 tax data +
  staleness gate; R5 report; R6 disclaimers and fixtures.
- **M9 Google Sheets.** Decided: no adapter and no Google sign-in; households download
  the workbook (ADR-0019).
- **M10+ Community**: FSA/reimbursements, employer pension add-ons, home purchase. (The web
  front door shipped in M5; `hfk plan edit` was superseded by the `HFK Plan` tab.)
