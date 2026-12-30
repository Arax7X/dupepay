# Using Dupepay

Needs Python 3.10 or newer and nothing else.

```sh
pip install git+https://github.com/Arax7X/dupepay
dupepay invoices.csv
```

The file needs `supplier`, `number`, `date` (YYYY-MM-DD) and `amount` (like 1234.50)
columns. `--high-only` keeps the likeliest ones, `--json` prints a report. Exit code 1
means there is something to look at. These are candidates to check, not proof.

Each pair has an ID in square brackets. After checking one that is fine, put its ID in a
file and pass `--ignore-file checked.txt`, so it isn't reported again.

## In GitHub Actions

Keep the files in a folder of a private repository and check them on every pull request. All files in the folder are compared with each other.

```yaml
name: Dupepay
on: pull_request
permissions:
  contents: read
jobs:
  dupepay:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: Arax7X/dupepay@v0.4.0
        with:
          path: invoices
```

## Development

```sh
python -m unittest discover -s tests
```

## Other column names and European amounts

```sh
dupepay invoices.csv --column supplier=Vendor --column amount=Total --decimal-comma
```

## Checking a payment run

```sh
dupepay paid-invoices/ --new this-week.csv
```

The invoices in `--new` are compared with each other and with the history. Pairs that are only
in the history are left out. `--new` can be repeated.

## Small amounts

`--min-amount 100` reports only duplicates of 100 or more, so the review starts where money is at stake.

## Currencies

If the file has a `currency` column, rows in different currencies are never matched. For another
header, add `--column currency=Ccy`.

## Other date formats

`--date-format %d/%m/%Y` reads `05/11/2026` as 5 November. Use `%m/%d/%Y` for US files.

## Markdown report

`--markdown` prints the possible duplicates as a table to paste into an approval note.

## Spreadsheet export

`--csv > duplicates.csv` opens in Excel for the person who checks the pairs.
