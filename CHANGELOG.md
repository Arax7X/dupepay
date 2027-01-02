# Changelog

## Unreleased

- `--write-ignore` records checked pairs.
- `--since` leaves out old pairs.
- Invoices of zero are no longer reported as duplicates; there is nothing to pay twice.
- `--csv`, `--markdown` and `--github` mention the credit note too; before, only the plain and `--json` output did.
- The total of money paid twice is worked out quickly when there are tens of thousands of duplicates.
- An ID pasted into the ignore file with its square brackets is recognised.
- An amount with the minus after it, such as `5.00-`, is read.
- A date with a time, such as `2026-12-31 00:00:00`, is read.
- Tab-separated files, and files that start with a `sep=;` line, are read.
- Redirected output on Windows no longer crashes on file names with letters outside its codepage.
- Cutting the output short, as with `| head`, no longer ends in an error.
- A `€` or `£` in the currency column is the same currency as `EUR` or `GBP`; before, such a duplicate was missed.
- Large files with thousands of invoices of the same amount are checked in seconds instead of many minutes.
- A credit note from `Mueller` is mentioned on a duplicate from `Müller`.
- `Smith & Sons` and `Smith and Sons` count as one supplier.
- Two entries such as `2026/001` and `2026001` are reported even when their dates differ.
- An unreadable date now names the `--date-format` to use.
- A rejected amount such as `1 250,00` now points to `--decimal-comma`.
- `--new FILE` reports only duplicates that involve the invoices about to be paid, so old pairs in the history do not come up again.
- A CSV line with more values than columns, such as an unquoted `1,234.50`, is refused instead of being read as `1`.
- With `--decimal-comma`, amounts such as `1 234,50` are read instead of stopping the run.
- `--column currency=HEADER` reads the currency from a column with another name, such as `Ccy`.
- `--csv` exports the pairs for spreadsheets.
- `--markdown` prints a table of possible duplicates.
- The total paid twice is given per currency, and a credit note in another currency no longer marks a pair.
- An invoice entered three times counts two extra payments in the total, not three.
- A credit note entered twice is no longer subtracted from the total paid twice.
- `--date-format %d/%m/%Y` reads dates as your system exports them.
- Amounts exported as `1,234.50` are read.
- A pair is marked when the supplier also sent a credit note for the same amount, as it may already be settled.
- An ignored pair stays ignored when a new export writes `100` instead of `100.00`. IDs of pairs whose amount was not written with two decimals change once.
- The same figure in two currencies is no longer reported, when the file has a `currency` column.
- Files ending in `.CSV` are no longer skipped when you pass a folder.
- A bad `--min-amount` value is reported instead of crashing.
- `--min-amount` leaves out small duplicates.
- The total of high-confidence duplicates is shown.

## 0.4.0

- Finds more duplicates: spaced or extra legal forms, Mueller for M\u00fcller, a missing number prefix, O typed for 0

## 0.3.0

- Pairs have IDs, and `--ignore-file` hides ones already checked

## 0.2.0

- New GitHub Action that marks problems on pull requests
- Folders can be given as well as files
- Duplicates are found across files

## 0.1.0

- First version
