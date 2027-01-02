# Dupepay

Find invoices that are about to be paid twice, including retyped numbers and suppliers spelled two ways.

**Why I built it:** Accounting systems often only catch an exact repeat, and double payments are a chore to claw back.

For a monthly round, `--since 2027-01-01` leaves out pairs that are entirely older.

Checked them all and they are fine? `--write-ignore checked.txt` records them, and `--ignore-file checked.txt` keeps them quiet next time.
