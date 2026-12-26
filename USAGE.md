# Using Dupepay

Needs Python 3.10 or newer and nothing else.

```sh
pip install git+https://github.com/Arax7X/dupepay
dupepay invoices.csv
```

The file needs `supplier`, `number`, `date` (YYYY-MM-DD) and `amount` (like 1234.50)
columns. `--high-only` keeps the likeliest ones, `--json` prints a report. Exit code 1
means there is something to look at. These are candidates to check, not proof.

## Development

```sh
python -m unittest discover -s tests
```
