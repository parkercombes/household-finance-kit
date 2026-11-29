# Usability Sessions (M5-14)

Last verified: 2026-11-29

This records where a household member who does not program stalled while following the README. `M5-14` in [ROADMAP](ROADMAP.md) defines the session. Participants are not named.

## Session 1, 2026-11-28 (partial)

A Mac with no prior setup. The participant started from the repository page on GitHub and followed the README's terminal install, not the double-click installer, which the README still called planned. The session stopped at the install step, so nothing after install was tested and `M5-14` stays open.

| # | Stall point | Outcome |
|---|---|---|
| 1 | Install begins with "Install uv" and a link, with no command to run. | Fixed 2026-11-28: [Install](../README.md#install) gives the command for a Mac and for Windows. |
| 2 | The README never says how to open or use a terminal. | Fixed 2026-11-28: Install step 1. A path with no terminal is `M5-23`. |
| 3 | Installing uv felt odd and needed the terminal. | `M5-22`: the double-click installer installs uv itself. |
| 4 | Requirements says `.xlsm` without saying what it is. | Fixed 2026-11-28: Requirements explains the two Excel file endings. |
| 5 | Requirements mentions a "hook" without saying what it is. | Fixed 2026-11-28: the sentence now says what the guard is and that a household can ignore it. `M5-15` moves developer material lower. |
| 6 | After installing uv, the message about adding a folder to `PATH` or restarting the shell meant nothing to the participant. | Fixed 2026-11-28: Install step 3 says to close the terminal window and open a new one. |
| 7 | The first install command shown, `uv tool install household-finance-kit`, failed with "not found in the package registry". The command that works came one paragraph later. | Fixed 2026-11-28: the README shows only the command that works. The short form waits on `M0-08`. |
| 8 | uv printed a `warning:` line before the error, which read as part of the failure. | Fixed 2026-11-28: Install step 4 says a warning is not a failure. |
| 9 | Background and project status come before any instruction. | `M5-23` puts a quickstart first; `M5-15` rewrites the rest. |

## Session 2, 2026-11-29 (partial)

The same Mac and participant. hfk was installed and the setup page opened in the browser. The participant chose their own workbook, one started some time ago and not kept up, instead of the sample workbook, and answered the first question, who is in the household. The session stopped at the next step, so the account, category and plan questions and the reports were not tested and `M5-14` stays open.

| # | Stall point | Outcome |
|---|---|---|
| 10 | The setup page stopped with `Invalid Tiller category type ... value='Expense '`. The cell held `Expense` and a trailing space, which cannot be seen in a spreadsheet. | Decision 2026-11-29: hfk stays strict and keeps rejecting the cell. The README and [TILLER-SETUP](TILLER-SETUP.md) say a space after a value counts and to retype a cell that looks right but is rejected. |
| 11 | Nothing in the README says how to set up the Tiller spreadsheet in the first place, or what state it must be in before hfk can read it. | Fixed 2026-11-29: [TILLER-SETUP](TILLER-SETUP.md) goes from creating the Tiller spreadsheet to downloading a copy hfk accepts, and the README's [Get Your Tiller Workbook Ready](../README.md#get-your-tiller-workbook-ready) section sums it up and links to it. `M5-23` carries it into the quickstart. |

## Still to test

The next session should use the double-click installer (`M5-22`) and go from install through opening the reports, first with the sample workbook and then with the participant's own.
