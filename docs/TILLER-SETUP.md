# Setting Up a Tiller Spreadsheet for hfk

Last verified: 2026-12-13

Tiller is a paid service that copies transactions from your linked banks and cards into a spreadsheet that you own in Google Sheets or Microsoft Excel. `household-finance-kit` (`hfk`) is an unofficial, read-only toolkit. It is not affiliated with Tiller. It reads only a downloaded copy of your spreadsheet, and it never changes the spreadsheet itself. This page takes you from having no Tiller spreadsheet to having a downloaded workbook that `hfk` will accept. Tiller may offer a free trial, but terms change, so see Tiller's site for current pricing and trial details.

## Create your spreadsheet and link your accounts

Google Sheets is the main path here. Tiller's own pages show each screen: [Get started in 3 easy steps](https://help.tiller.com/en/articles/3279668-get-started-in-3-easy-steps) and [Getting started with Tiller for Google Sheets](https://help.tiller.com/en/articles/3278684-getting-started-with-tiller-for-google-sheets). In outline:

1. Sign up on Tiller's site with a Google or Microsoft account. This takes you to the Tiller Console, Tiller's own web page for your accounts and spreadsheets.
2. On the Tiller Console, click **Add Accounts**. Type the name of your bank, such as `Example Bank`, select it, and follow the prompts to sign in and grant access. Add your other banks and cards the same way.
3. On the Tiller Console, click **Start with Google Sheets**. This creates your Foundation Template, the spreadsheet Tiller starts you with.
4. Click **Use template** in the upper right. This puts a copy of the spreadsheet in your own Google Drive. Give it a name.
5. Install the Tiller Money Feeds add-on from the Google Workspace Marketplace and authorize it. The add-on is the piece that brings your bank data into the spreadsheet.
6. Back in the spreadsheet, sign in from the Tiller Money Feeds sidebar, click **Get started**, then **Link sheet**.
7. Put a check mark next to each account that should feed this spreadsheet, then click **Confirm**.

Tiller then fills the spreadsheet with your transactions and balances. Direct Fills happen automatically shortly after your bank refreshes. Sidebar Fills are manual, or run on a timer about every six hours. See the [Tiller for Google Sheets FAQ](https://help.tiller.com/en/articles/3278747-tiller-for-google-sheets-faq).

## The sheets that hfk reads

Tiller's Foundation Template creates several sheets. `hfk` needs three of them: `Transactions`, `Categories`, and `Balance History`.

- `Transactions`: every transaction pulled from your linked accounts, ready to review and categorize.
- `Categories`: the list of category names, the group each category belongs to, and its type.
- `Balance History`: a balance record for each linked account on each refresh. This sheet is hidden by default in some templates, and that is fine. `hfk` still reads it.

Tiller says the `Transactions` and `Balance History` sheets are mandatory for Tiller Money Feeds to function. Do not rename any of these three sheet tabs, and do not rename their column headings. Tiller specifically warns that renaming the `Transactions` tab prevents data from being pulled in. You may add your own columns; `hfk` reads only the columns whose names it expects and leaves the rest alone. See Tiller's Foundation Template overview and sheet-editing notes for the background: [What is the Tiller Foundation Template?](https://help.tiller.com/en/articles/3250724-what-is-the-tiller-foundation-template) and [Editing the Transactions sheet](https://help.tiller.com/en/articles/432679-editing-the-transactions-sheet).

## Set up the Categories sheet

Every category on the `Categories` sheet needs a `Group` and a `Type`. `Group` is any label you choose for organizing categories. `Type` must be exactly one of three values: `Expense`, `Income`, or `Transfer`.

- `Expense`: money you spent, such as groceries or utilities.
- `Income`: money you earned, such as a paycheck.
- `Transfer`: money you moved between your own accounts, such as paying a credit card from a checking account.

`hfk` is strict about the `Type` column. A cell that says `Expense` with an extra space typed after it is rejected, and a trailing space is invisible in the cell. If `hfk` rejects a cell that looks correct, click the cell, delete everything in it, and type the word again. Tiller's help centre does not say whether this cell is a dropdown or free text; it only warns that any type other than `Income`, `Expense`, or `Transfer` breaks Foundation Template features. For Tiller's guidance on customizing categories, see [Customizing categories](https://help.tiller.com/en/articles/3250769-customizing-categories).

When `hfk` finds an invalid type, it stops and prints an error like this:

```text
Invalid Tiller category type: sheet=Categories, row=28, column=Type, value='Expense ', expected=Expense, Income, Transfer
```

Read the error from left to right. It names the sheet (`Categories`), the row number, the column (`Type`), the exact value found (`Expense ` with a trailing space), and the values that are allowed (`Expense`, `Income`, `Transfer`). Fix that one cell, then download a fresh copy of the workbook and try again.

## Give every transaction a category

`hfk` makes no report while any transaction has an empty `Category` cell, so every transaction needs one. Use only categories that are listed on the `Categories` sheet. A new spreadsheet starts with a few months of transactions and no categories, so this is the longest part of the setup; it does not have to be done in one sitting.

Tiller has tools that do most of this for you. `hfk` does not guess categories itself ([ADR-0024](DECISIONS.md#adr-0024-the-reader-reports-every-uncategorized-transaction-at-once)). All three are described on Tiller's page [How to use AutoCat for automatic categorization](https://help.tiller.com/en/articles/3792984-autocat-for-google-sheets):

- **Rules from Past 90 Days**, in AutoCat's Rule Builder in the Tiller Money Feeds sidebar, looks at your recent transactions and suggests rules that match on the description.
- **Description Match**, in Google Sheets, categorizes a transaction the way you categorized earlier ones with the same description.
- **AI Suggest** sends your uncategorized transactions to an AI model to suggest categories. It is off unless you turn it on; whether to use it is your choice.

You can also categorize by hand, or have AutoCat run by itself:

1. By hand: on the `Transactions` sheet, click the `Category` cell for a transaction. Use the dropdown, or type the first few letters of the category and press Enter.
2. With AutoCat: turn on AutoCat's **Auto Run on Fill** setting so it categorizes transactions as they are added. You can reach this setting from the gear icon next to AutoCat in the Tiller Money Feeds sidebar, or from the spreadsheet Settings on the Tiller Console.

Tiller's help does not say how to find the rows that still have no category. As ordinary Google Sheets practice, you can turn on a filter on the `Category` column and show only blanks. Tiller's guides on manual and automatic categorization are here: [Categorizing transactions](https://help.tiller.com/en/articles/1886250-categorizing-transactions) and [How to use AutoCat for automatic categorization](https://help.tiller.com/en/articles/3792984-how-to-use-autocat-for-automatic-categorization).

## Checklist before you download

Before you download a copy for `hfk`, check these four things:

1. At least one full month of transactions has finished. `hfk` reports only on months that have ended.
2. The data is current. `hfk doctor` warns when the newest transaction is more than 14 days old.
3. Every category on the `Categories` sheet has a `Group` and a valid `Type`.
4. No transaction on the `Transactions` sheet has an empty `Category` cell.

## Download a copy for hfk

`hfk` reads a file on your computer, not the live spreadsheet. To make that file:

1. Open the spreadsheet in Google Sheets.
2. At the top, click **File**, then **Download**.
3. Choose **Microsoft Excel (.xlsx)**.

The download is a snapshot. After you change anything in Tiller, such as adding a category or fixing a transaction, download again and point `hfk` at the new file. Google's Docs help describes the download menu in general: [Download a file](https://support.google.com/docs/answer/49114).

The `HFK Plan` sheet is not part of this page. `hfk`'s setup gives you the rows to paste into that sheet later.

## If you use Excel instead

Tiller also works in Microsoft Excel. The same three sheet names apply: `Transactions`, `Categories`, and `Balance History`. The same category rules apply too. In Excel, you bring in data by clicking the **Fill** button in the Tiller Money Feeds add-in task pane, and you click it any time you want new transactions and balances. The saved workbook file is what `hfk` reads, so there is no separate download step. Tiller's Excel getting-started guide is here: [Getting started with Tiller for Microsoft Excel](https://help.tiller.com/en/articles/2283680-getting-started-with-tiller-for-microsoft-excel).

## When hfk reports a problem

`hfk` stops at the first problem it finds and names the sheet, row, and column. Transactions with no category are the exception: `hfk` names all of them at once, with a count and the row numbers, like `count=4, rows=3-5, 9`. Fix the cell in your Tiller spreadsheet, not in the downloaded copy, so the fix is still there next time. Then download a fresh copy, and point `hfk` at the new download. With a spreadsheet that was left half set up, expect to repeat this a few times.

For the full list of sheets and columns `hfk` reads, see [TILLER-SCHEMA](TILLER-SCHEMA.md). When the downloaded workbook is in your `hfk` data folder, continue with the [Getting Started](../README.md#getting-started) steps in the README.
