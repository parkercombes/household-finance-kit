# Extensions

Last verified: 2026-12-06

This document describes the extension API for `hfk`. Each section says whether it is implemented, with its roadmap item, or planned. See the [README milestone table](../README.md#milestones) for milestone status. The design baseline is [DESIGN-BRIEF](DESIGN-BRIEF.md).

## What an extension is

An extension is a Python package that adds a bounded feature on top of the core household-finance-kit engine. It may add CLI commands, report sections, validation rules, and doctor checks, but it must not change the meaning of the core ledger or write to the user's Tiller workbook.

The API treats extensions as clients of the lower layers:

- Source adapter reads Tiller into a normalized ledger.
- Ledger exposes frozen transaction, category, account, balance, and ledger objects.
- Config loads and validates `household.yaml`, `declarations.yaml`, and the `HFK Plan` sheet.
- Engine provides pure finance calculations over ledger plus config.
- Extensions import engine, ledger, and config APIs to add optional behavior.
- Presentation exposes CLI and renderers.

That boundary matters because `hfk` is public software used with private household data. Extensions must be testable using synthetic fixtures, must fail loudly when required configuration is missing, and must keep private instance facts outside this repository.

## Discovery

Implemented (M6-01): `hfk.ext.discover_extensions()` finds extensions through the Python entry-point group `hfk.extensions`. An installed package registers one target under that group: the extension object, its class, or a function that returns it. Discovery loads every entry point in name order. A package that fails to import is reported as a problem naming the entry point; it never stops other extensions or core. Core then validates each extension against the contract (M6-02), loads config only for the extensions the household enables (M6-03), and runs their doctor hooks (M6-04). Implemented (M7-01): every installed extension's `commands()` become `hfk` subcommands. Each gets `--home` and `--today` from core plus its own arguments. Before `run(args, context)` is called, core checks that the household enabled the extension and loads its config; the `hfk.ext.CommandContext` carries `home`, `household`, `declarations`, `config`, `today`, and `load_ledger()`. An extension may not take a core command's name. The contract checks `report_sections()`, but core does not yet place those sections in its own reports or in `hfk serve`; the built-in extensions report through their own commands instead. No roadmap item covers this yet.

Illustrative `pyproject.toml` snippet:

```toml
[project]
name = "hfk-example-extension"
version = "0.1.0"
dependencies = ["household-finance-kit"]

[project.entry-points."hfk.extensions"]
example = "hfk_example_extension:extension"
```

The name on the left is the entry-point name, which must equal the extension's `name`. The target on the right is the extension object described below, its class, or a function that returns it.

## The contract

Implemented (M6-02): `hfk.ext.validate_extension` checks every member below and reports every problem at once in one `ContractError`. `hfk.ext.load_extensions()` discovers and validates; an extension that breaks the contract is refused and reported, never half-used.

| Member | Required | Rule |
|---|---:|---|
| `name` | Yes | A lowercase identifier, such as `settle_up`, equal to the entry-point name. Households enable it by listing it under `extensions` in `household.yaml`. |
| `version` | Yes | The extension package's own version, as a non-empty string. |
| `contract_version` | Yes | `MAJOR.MINOR.PATCH`. This hfk supports contract major version 1; any other major version is refused loudly. |
| `config_section` | Yes | `None` when the extension needs no config, or the file name of its own input file in the instance, such as `retirement.yaml`. Core file names are refused. Sections inside `household.yaml` or `declarations.yaml` are not allowed ([ADR-0016](DECISIONS.md#adr-0016-an-extensions-config-is-a-file-of-its-own-in-the-instance)). |
| `schema` | When `config_section` is set | A callable `schema(data, path)` that validates the loaded mapping and returns the extension's config object, raising `hfk.config.ConfigError` naming the file, key path, and fix. `None` when `config_section` is `None`. |
| `requires` | Yes | A mapping with optional `ledger_fields` (names of `Ledger` fields: `transactions`, `categories`, `balances`, `accounts`) and `extensions` (other extension names). |
| `commands()` | Yes | Returns `hfk.ext.ExtensionCommand` objects: `name`, `help`, `configure(parser)`, and `run(args, context)` returning an exit code. The contract check runs each `configure` on a scratch parser that already has `--home` and `--today`; one that raises, or adds an argument core already adds, is a contract break. |
| `report_sections()` | Optional | Returns `hfk.ext.ReportSection` objects: `name`, `title`, and `build(context)` returning a report object. |
| `doctor` | Yes | A callable `doctor(context, config)` that returns `hfk.engine.Diagnostic` objects. |

The contract is intentionally small. Extensions should use the core engine for shared calculations instead of each inventing its own ledger parser, date rules, money handling, or config semantics.

## A minimal extension

```python
"""A minimal hfk extension."""

from hfk.config import ConfigError
from hfk.ext import ExtensionCommand


def _schema(data, path):
    reason = data.get("enabled_reason")
    if not isinstance(reason, str) or not reason.strip():
        raise ConfigError(
            "enabled_reason is required",
            file=path,
            key="enabled_reason",
            fix="write one sentence saying why the household uses this extension",
        )
    return {"enabled_reason": reason}


def _run(args, context):
    print("example report")
    return 0


class ExampleExtension:
    name = "example"
    version = "0.1.0"
    contract_version = "1.0.0"
    config_section = "example.yaml"
    schema = staticmethod(_schema)
    requires = {"ledger_fields": ["transactions", "categories"], "extensions": []}

    def commands(self):
        return [ExtensionCommand("example", "Print the example report.", lambda parser: None, _run)]

    def report_sections(self):
        return []

    def doctor(self, context, config):
        return []


def extension():
    return ExampleExtension()
```

The imports show the rule: extensions may import the engine, ledger, and config layers. The core package never imports this extension directly; discovery happens through entry points.

## Config sections and validation

Each extension owns its configuration. Implemented (M6-03): an extension's config is a separate YAML file in the private instance directory, named by its `config_section`, such as `retirement.yaml`. An extension never owns a section inside `household.yaml` or `declarations.yaml` ([ADR-0016](DECISIONS.md#adr-0016-an-extensions-config-is-a-file-of-its-own-in-the-instance)).

`hfk.ext.load_enabled_extensions(home, household=..., installed=...)` reads config only for the extensions listed under `extensions` in `household.yaml`. The file of an extension that is not enabled is never opened, so a stale or half-written file cannot break anything. For an enabled extension, every problem is a `ConfigError` naming the file, key path, and fix:

- An enabled extension that is not installed names its `extensions[N]` entry in `household.yaml`.
- An enabled extension whose required extensions (`requires.extensions`) are not enabled names the missing one.
- A missing config file, unparseable YAML, or a value the extension's `schema` rejects names the extension's file.

Implemented (M6-04): `hfk doctor` reports these problems and runs each enabled extension's own `doctor(context, config)` after the core checks. The context is an `hfk.engine.DoctorContext` with `home`, `household`, `declarations`, `ledger` (each `None` when it failed to load) and `today`.

- An entry point that failed to load or broke the contract is `extension-unavailable`: an error when the household enabled it, a warning otherwise.
- A config problem is `extension-config`, naming the file and key; the extension's own doctor is then skipped.
- A doctor hook that raises, or returns something other than `Diagnostic` objects, is `extension-hook-failed` naming the extension. The core checks, the readiness section, and the other extensions still report.
- A disabled extension's hook never runs.
- If an extension requires a ledger field that the selected source adapter cannot provide, the command stops before producing numbers.
- If config conflicts, the extension reports the conflict instead of guessing.

The public toolkit repo may include example config using Alex and Sam only. Real household data, employer details, balances, account numbers, addresses, emails, and product brands belong only in private instance repos.

## Rules

The extension boundary is part of the privacy and correctness model.

- Core never imports an extension by package name. It only discovers entry points.
- Extensions import only `hfk.engine`, `hfk.ledger`, `hfk.config`, and the `hfk.ext` contract types (`ExtensionCommand`, `ReportSection`), plus their own package code. The core layers never import `hfk.ext`; `tests/test_extensions.py` checks that.
- Extensions never write to Tiller. They may read the normalized ledger produced by the source adapter and may write generated reports under the user's private output directory.
- Public extensions must not include real data. Tests and docs use the synthetic fixture, Alex, Sam, Example Bank, and round example numbers.
- Extensions must be deterministic for the same input files.
- Extensions must make unfinished-period rules explicit. A feature that could produce misleading in-progress numbers must stop or clearly label them.
- Extensions must include `doctor()` checks for stale external data, missing private inputs, and unsupported configurations.

## Built-in-first extensions

`settle_up` (M7) and `retirement` (M8) are built-in-first extensions. They ship inside the `household-finance-kit` distribution as subpackages of `hfk.ext` and register through its own `hfk.extensions` entry points, so one install brings them, yet core still discovers them like any other extension and never imports them. A household turns each on by listing it under `extensions` in `household.yaml`.

### `settle_up`

Implemented (M7-01): the `settle_up` extension is registered through the `hfk.extensions` entry point in this distribution's `pyproject.toml`, and `hfk doctor` reports an error when it is enabled for a household that does not list exactly two people. `settle_up` computes a monthly statement for exactly two people (M7-02 to M7-07, below). It is intended for a household that would otherwise maintain a manual settle-up spreadsheet, but wants the calculation to come from the read-only Tiller ledger plus a small private YAML file for off-ledger items.

Scope and limits:

- Exactly two people are supported.
- The default split is weighted 50/50.
- Other two-person weights are allowed when declared, such as 60/40.
- Larger groups are explicitly out of scope for the built-in extension and open to the community.
- The extension never settles an unfinished month (M7-05): the current month, including its last day, and any future month are refused before the workbook is read.
- The extension never writes to Tiller.

Implemented (M7-02, `hfk.ext.settle_up.shares`): on-ledger shares come from the core share function: account ownership weights from `household.yaml`, overridden per transaction by the `sharing` rules in `declarations.yaml`. The extension declares no sharing rules of its own, so a joint bill paid from one person's account is split the same way in settle-up and in the scorecard. The result is a shared expense allocation, not a mutation of the ledger.

Implemented (M7-03, `hfk.ext.settle_up.items`): off-ledger shared items live in `shared-items/YYYY-MM.yaml` in the private instance. Each item needs `label`, a positive `amount`, `paid_by` and `weights` naming people from `household.yaml` (weights sum to exactly 1), and a declared `bucket`. A month without a file has no shared items, and `hfk doctor` reports every bad file, including one not named after a month. These are costs not present in the user's Tiller workbook, such as a bill paid from another person's untracked account. Example using only fictional data:

```yaml
schema_version: 1
items:
  - label: "Example utility bill"
    amount: 120.00
    paid_by: alex
    weights: {alex: 0.5, sam: 0.5}
    bucket: "Fixed Essential"
  - label: "Example shared supplies"
    amount: 40.00
    paid_by: sam
    weights: {alex: 0.5, sam: 0.5}
    bucket: "Variable Essential"
```

Implemented (M7-04): `hfk settle YYYY-MM [--format text|csv|html]` prints the statement for a finished month: category totals of the shared charges and shared items, what each person paid and owes, their net, and the one transfer that settles it. A shared charge is one both people owe part of, or one that a person owes wholly and the other paid part of, such as a `{sam: 1.0}` sharing rule on a card Alex pays; a charge the same person paid and owes is left out. Who owes comes from the core share function. Who paid is the account's single owner, or the payer weights in the extension's own `settle_up.yaml` for a shared account (ADR-0017); a shared charge on a shared account with no payer entry is an error naming the account. `hfk doctor` checks `settle_up.yaml` against `household.yaml`. Implemented (M7-07): `--format paste` prints a tab-separated block (categories, total, paid, owes and net per person, and the transfer) that a household pastes into its own settle-up tab. The workbook stays read-only: settle-up opens it only through the read-only loader and never saves it.

Implemented (M7-06): `hfk settle YYYY-MM --compare FILE` checks the statement against a hand-built one written as YAML (`month`, optional `categories`, `paid`, `owes`, `transfer`; the format is in `hfk.ext.settle_up.regression`). It lists every figure more than one cent apart and exits 1 if there are any; nothing is adjusted to make them agree. Regression testing should compare the computation against a hand-built historical statement to the cent. The private instance owner can create a small expected statement from a finished month, run the synthetic or private fixture locally, and confirm that category totals, paid amounts, owed amounts, and net transfer match. Public tests must use synthetic data only.

### `retirement`

`retirement` is an income-vs-need model. It models mechanics, not advice. It must not recommend financial products, claiming strategies, Roth conversion plans, or optimized behavior.

Input lives in `retirement.yaml` in the private instance. The extension is registered through this distribution's `hfk.extensions` entry point; a household enables it with `extensions: [retirement]`.

Implemented (M8-01, `hfk.ext.retirement.schema`): `people` maps every person slug from `household.yaml` to a `birth` year-month and a `retire_year`, and `assumptions` holds a required `until_age` (the track runs through the year the youngest person reaches it) and an optional annual `inflation` such as `0.025`. A rate above `0.20` is refused, because `2.5` meant as 2.5 percent would otherwise be read as 250 percent. `hfk doctor` checks the file when the extension is enabled. See `examples/retirement.example.yaml`.

Implemented (M8-02, `hfk.ext.retirement.income`): `income` lists typed streams, each a monthly amount in today's dollars with a required `cola`:

- `social_security` lists `claim_ages`, the monthly benefit for each claim age from 62 to 70 that the household wants to compare. Per ssa.gov, a benefit can be claimed from 62 (early), at 67 (full retirement age) or as late as 70 (delayed); any whole age in that range may be listed. A scenario picks one listed age per person; hfk never picks one. The stream starts in the year the person reaches that age, pays for the months from the birth month on in that year, and pays twelve months a year after that.
- `pension`, `account_drawdown` and `other` take `monthly`, `start_year` and an optional inclusive `end_year`. An `account_drawdown` is the withdrawal the household declares; no account balance is modelled.
- `cola: full` keeps a stream flat in today's dollars. `cola: none` keeps it flat in nominal dollars, so its real value falls by `inflation` each year after it starts. A number is a nominal growth rate, converted to real with `inflation`. `inflation` is required as soon as any stream is not `full` (ADR-0008).

Implemented (M8-03, `hfk.ext.retirement.expenses`): `expenses.items` lists monthly costs in today's dollars, each for the household or one person (`who`), optionally limited by `start_year` and `end_year`. They stay flat in today's dollars: `inflation` never touches them (ADR-0008). One item may declare `real_growth`, a yearly rate above prices, and must then give a `reason`. `expenses.seed_from_plan: {month: YYYY-MM}` turns every line of the household's `HFK Plan` sheet effective in that month into an expense, with its description, person and amount, before the listed items.

Implemented (M8-04, `hfk.ext.retirement.tax`): federal tax tables are versioned YAML data files tagged with `tax_year` and a `source` naming the official IRS or SSA publication behind every figure. They ship in `hfk/ext/retirement/tax_data/`. `retirement.yaml`'s `tax` section declares `filing_status` (`married_joint` or `single`), `max_data_age_years` (the staleness limit), and `state`: the `none`, `flat` or `bracket` module, with the household's own state figures. The newest table is refused when it is more than `max_data_age_years` older than the current year (ADR-0005). The first table, `us-federal-2026.yaml`, holds the 2026 brackets and standard deductions from IRS Rev. Proc. 2025-32 and the Social Security base amounts from IRS Publication 915 (2026). With no table installed, the extension stops with "no federal tax table is installed". The age-based deductions for people 65 and older are not modelled yet (proposed ADR-0020).

Implemented (M8-05, `hfk.ext.retirement.report`): `hfk retirement --claim-age alex=67 --claim-age sam=67 [--format text|csv|html] [--tax-table PATH]` prints the calendar-year track in today's dollars, priced in the current year. The household view shows income, ordinary taxable income, Social Security and its taxable part, federal tax, state tax, need, and the gap (income minus both taxes and need). The per-person view shows each person's own income and own expenses before tax. Following ADR-0018, every non-Social-Security stream declares `taxable: full | none`, and the `flat` and `bracket` state modules declare `social_security: taxed | exempt`. Federal brackets and the standard deduction stay flat in today's dollars, and the Social Security base amounts shrink by `inflation` each year after the table's tax year. It uses the newest installed federal table; `--tax-table` names a table file to use instead.

Claim-age scenarios are mutually exclusive alternatives, not a timeline. For example, a Social Security claim-age scenario compares separate possible starts; it does not imply that a person claims at several ages over time.

Implemented (M8-06): the text and HTML reports open with a mechanics-not-advice disclaimer and end with the out-of-scope note below; the CSV stays a plain table. `examples/retirement.example.yaml` and `tests/fixtures/us-federal-synthetic.yaml` are the synthetic fixtures (Alex and Sam, round, made-up figures).

Out of scope for the built-in extension:

- Monte Carlo simulations.
- Optimisation.
- Roth conversion strategy.
- Product selection.
- Personalized financial advice.

## Public and private extension packages

Some models belong outside the public toolkit. Employer-specific pension schedules, home-purchase modeling, reimbursement workflows, and local household conventions can live in separate packages. They may be public community packages when they contain no private data, or private repos when they encode employer rules or household-specific assumptions.

A private extension can be kept in a private Git repository and installed into the same Python environment as `hfk` (for example `uv tool install https://github.com/parkercombes/household-finance-kit/archive/refs/heads/master.zip --with <path or URL of the private package>`; the short form `uv tool install household-finance-kit` waits on PyPI, `M0-08`). The private instance enables it by name in config. There is no instance-local `extensions/` directory: discovery is entry points only (ADR-0006), so a private extension is installed, not dropped into the instance. The public toolkit should never import that private package directly and should never include its data in tests, examples, or docs.

Boundaries for every extension package, public or private:

| Boundary | Rule |
|---|---|
| Registration | One `hfk.extensions` entry point whose name equals the extension's `name`. |
| Dependency | Depend on `household-finance-kit`; declare `contract_version` for the contract you built against. |
| Imports | `hfk.config`, `hfk.ledger`, `hfk.engine`, and the `hfk.ext` contract types only. Never `hfk.cli`, `hfk.render` internals, or `hfk.source` file handling. |
| Data | Read the ledger and config core hands over. Never open or write the Tiller workbook. Write only generated output under the instance's `out/`. |
| Config | Your own YAML file in the instance, validated by your `schema` (ADR-0016). |
| Privacy | A public package carries only Alex, Sam, `Example Bank`, and round numbers, and runs a privacy scan before publishing. A private package stays in a private repository. |
| Advice | Show arithmetic and scenarios only. Never recommend products, tax strategy, claiming strategy, or investments. |

## Community extension candidates

These features are useful to some households but are deliberately **not core** and not built-in. Each is a candidate for a separate extension package, public or private, built on the contract above. Core will not grow them; a pull request adding one to core should be redirected to a package.

### FSA and reimbursement tracking

Flexible spending accounts, health savings reimbursements, and employer or insurer reimbursements are out of core.

- **Why not core:** these balances follow plan-specific rules: deadlines, carry-over limits, eligible expenses, and employer matching. The rules differ by employer and plan year, and getting one wrong produces a believable but wrong balance.
- **Shape of an extension:** its own config file (for example `reimbursements.yaml`) listing each claim with a date, amount, category, status, and reason; read-only use of the ledger to find the matching transactions; a `doctor()` that flags claims past their deadline; and a report of open and settled claims. It must not change how core shares or buckets a transaction.
- **Boundary:** a reimbursement does not rewrite the scorecard. If a household wants reimbursed spending excluded from a bucket, that judgement call belongs in `declarations.yaml` (an override or a non-spend group), not in the extension.

### Employer pension add-ons

Employer-specific pension schedules (a national civil-service pension, a company's own formula, survivor options) are out of core and out of the built-in `retirement` extension.

- **Why not core or `retirement`:** each schedule is one employer's rules: accrual rates, service credit, final-salary averaging, early-retirement reductions, and survivor elections. Building them into the generic extension would encode one employer's rules for every household, and the rules change with each plan amendment.
- **Shape of an extension:** a separate package (public when the schedule is public law or a published plan, private when it encodes an employer's internal rules or a household's own record) that reads its own config file and works out a monthly benefit by its formula. The household then enters that amount as a `pension` stream in `retirement.yaml`, with `cola` and `taxable` declared as usual. The `retirement` extension needs no change: it models a pension as a declared monthly amount.
- **Boundary:** mechanics, not advice. It may show the benefit at each retirement date the household asks about; it never recommends when to retire, which survivor option to take, or whether to take a lump sum.

### Home purchase modelling

Modelling a home purchase (down payment, mortgage amortisation, closing costs, property tax, and how buying changes the budget) is out of core and out of the built-in `retirement` extension.

- **Why not core:** core budgeting reports what happened against a plan; it does not project. The `retirement` extension projects income against need over decades and deliberately models no asset balances (an `account_drawdown` is a declared withdrawal, not an account). A home purchase needs both projections and balances, plus local rules (property tax, insurance, transfer taxes) that vary by place.
- **Shape of an extension:** its own config file (for example `home.yaml`) with the price, down payment, loan terms, and recurring costs as declared inputs; arithmetic only (an amortisation table and a monthly cost); and a report the household compares with its own plan. It may read the plan and the ledger, but never writes either.
- **Boundary:** mechanics, not advice. It never recommends whether, when, or what to buy, or which loan to take. A household that buys feeds the result back into core by adding plan lines in its `HFK Plan` sheet; the extension does not change the plan.

### Settle-up for more than two people

The built-in `settle_up` extension stays exactly two people (ADR-0004), and `hfk doctor` reports an error when it is enabled for any other household. Settling up among three or more people (housemates, group trips, multi-party reimbursements) is left to other implementers.

- **What core already provides:** the ownership model is N-person (ADR-0003). Account weights, `sharing` rules, and the one core share function (ADR-0009) already assign every transaction to any number of people, and every core report reads them. A larger settle-up needs no core change.
- **Why not built in:** with more than two people there is no single net transfer. Someone has to choose how debts are netted and who pays whom: pairwise, through one person, or by fewest transfers. Each is a policy choice that changes who sends money, so it belongs to a separate package that states its rule.
- **Shape of an extension:** a package with its own name (not `settle_up`) that reads owed amounts from `hfk.engine.share_transaction` exactly as `settle_up` does (`hfk.ext.settle_up.shares` is the pattern), declares its netting rule in its documentation and config, and never settles an unfinished month.

## Testing extensions

Extensions should test against the synthetic fixture (`hfk dev fixture`, or `hfk.source.fixture.build_fixture` from Python) and avoid real workbooks. `tests/ext_fixture.py` in this repository shows how to install a throwaway extension package for a test without pip: write the module and a `*.dist-info` directory with an `entry_points.txt`, then put the directory on `sys.path`. A good extension test suite should cover:

- Config validation success and failure.
- `doctor()` errors with exact file, key path, and fix guidance.
- Ledger edge cases such as transfers, hidden categories, null balances, and history start clamps when relevant.
- Finished versus unfinished period behavior.
- Renderer output using fictional data only.
- Privacy scan before publishing.

Command tests run the `hfk` CLI in a subprocess with the throwaway package's directory on `PYTHONPATH`; see `test_extension_commands_run_through_the_cli` in `tests/test_extensions.py`.

## Stability and versioning

The extension contract uses semver; this hfk supports contract `1.x`. The extension object declares `contract_version`; core compares it with the supported API range and rejects incompatible extensions loudly. Extension packages also have their own package `version`, which may change for bug fixes or feature additions.

Contract stability goal:

- Patch changes clarify docs or fix behavior without changing the interface.
- Minor changes add optional members or optional fields.
- Major changes may require extension authors to update code.

