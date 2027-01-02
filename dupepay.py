"""Find invoices that are about to be paid twice."""

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

__version__ = "0.4.0"
COLUMNS = ("supplier", "number", "date", "amount")
LEGAL = {"bv", "nv", "ltd", "limited", "llc", "inc", "gmbh", "sa", "sarl", "sas", "plc", "co",
         "ag", "kg", "ab", "oy", "srl"}


@lru_cache(maxsize=None)
def supplier_key(name: str) -> str:
    text = unicodedata.normalize("NFKD", name.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c)).replace(".", "")
    words = []
    single = False
    for word in re.findall(r"\w+", text):
        # "B V" is the same as "BV".
        if len(word) == 1 and single:
            words[-1] += word
        else:
            words.append(word)
        single = len(word) == 1
    return "".join(w for w in words if w not in LEGAL) or "".join(words)


@lru_cache(maxsize=None)
def name_keys(name: str) -> frozenset:
    """Every spelling a supplier name is known by."""
    spelled = name.casefold().replace("\u00e4", "ae").replace("\u00f6", "oe").replace("\u00fc", "ue")
    return frozenset(supplier_key(n) for text in (name, spelled)
                     for n in (text, text.replace("&", " and ")))


def same_name(a: str, b: str) -> bool:
    """Also treats M\u00fcller and Mueller as one supplier, and "&" as "and"."""
    return not name_keys(a).isdisjoint(name_keys(b))


@lru_cache(maxsize=None)
def _bare(number: str) -> str:
    return re.sub(r"[\W_]", "", number.casefold())


def _digits_only_match(a: str, b: str) -> bool:
    """INV-1001 and 1001: one of the two was entered without its prefix."""
    bare, full = sorted((a, b), key=len)
    return bare.isdigit() and len(bare) >= 3 and full.endswith("-" + bare) and full.count("-") == 1


def _look_alike(a: str, b: str) -> bool:
    """The letter O typed for a zero, or I and l for a one."""
    table = str.maketrans("oil", "011")
    one, two = _bare(a), _bare(b)
    return one != two and len(one) >= 3 and one.translate(table) == two.translate(table)


def _same_characters(a: str, b: str) -> bool:
    """2026/001 and 2026001: one was typed without the separator."""
    one, two = _bare(a), _bare(b)
    return len(one) >= 3 and one == two


@lru_cache(maxsize=None)
def number_key(number: str) -> str:
    """INV-00123, inv 123 and Inv123 are the same invoice number."""
    parts = re.findall(r"\d+|[^\W\d_]+", number.casefold())
    while len(parts) > 1 and parts[0] in ("invoice", "bill", "no", "nr", "number"):
        parts = parts[1:]
    return "-".join(p.lstrip("0") or "0" if p.isdigit() else p for p in parts)


def _typo(a: str, b: str) -> bool:
    """One character missing or added, or two neighbours swapped."""
    if a == b or min(len(a), len(b)) < 3:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return (len(diff) == 2 and diff[1] == diff[0] + 1
                and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    short, long = sorted((a, b), key=len)
    return len(long) - len(short) == 1 and any(
        long[:i] + long[i + 1:] == short for i in range(len(long)))


def _currency(text: str) -> str:
    """One name for each currency, so "\u20ac" and "EUR" are the same money."""
    code = text.strip().upper()
    return {"\u20ac": "EUR", "EURO": "EUR", "\u00a3": "GBP"}.get(code, code)


def _separator(handle):
    """(separator, lines to skip) for a CSV file, leaving it at the header line."""
    first = handle.readline()
    # Excel understands a first line such as "sep=;", and some exports write it.
    said = re.fullmatch(r'"?sep=(.)"?\r?\n?', first, re.IGNORECASE)
    if said:
        return said[1], 1
    handle.seek(0)
    return max(",;\t", key=first.count), 0


def read(path, rename=None, decimal_comma=False, date_format=None):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        delimiter, skipped = _separator(handle)
        reader = csv.DictReader(handle, delimiter=delimiter)
        names = [name.strip().lower() for name in reader.fieldnames or []]
        headers = dict(zip(names, reader.fieldnames or []))
        twice = [c for c in (*COLUMNS, "currency") if names.count(c) > 1]
        if twice:
            raise ValueError(f"column appears twice: {', '.join(twice)}")
        for column, header in (rename or {}).items():
            if header.lower() not in headers:
                raise ValueError(f"no column called {header!r}")
            headers[column] = headers[header.lower()]
        missing = [c for c in COLUMNS if c not in headers]
        if missing:
            raise ValueError(f"missing column(s): {', '.join(missing)}")
        rows = []
        for raw in reader:
            line = reader.line_num + skipped
            values = {c: (raw[headers[c]] or "").strip() for c in COLUMNS}
            if not any(values.values()):
                continue
            try:
                # An unquoted comma shifts the columns: 1,234.50 would be read as 1.
                if any((v or "").strip() for v in raw.get(None, [])):
                    raise ValueError("more values than there are columns; put quotes around "
                                     "values that hold the separator")
                # SAP and other systems write the minus after the number.
                values["amount"] = re.sub(r"^([^+-]+?)\s*-$", r"-\1", values["amount"])
                if decimal_comma:
                    # "1 234,50": a space, also a non-breaking one, can group thousands.
                    if re.fullmatch(r"-?\d{1,3}([ \u00a0\u202f]\d{3})+(,\d+)?", values["amount"]):
                        values["amount"] = re.sub(r"[ \u00a0\u202f]", "", values["amount"])
                    if "." in values["amount"] and not re.fullmatch(
                            r"-?\d{1,3}(\.\d{3})+(,\d+)?", values["amount"]):
                        raise ValueError(f"amount {values['amount']!r}; write it like 1.234,50")
                    values["amount"] = values["amount"].replace(".", "").replace(",", ".")
                elif re.fullmatch(r"-?\d{1,3}(,\d{3})+\.\d+", values["amount"]):
                    # "1,234.50" can only mean one thing; "1,234" could be either.
                    values["amount"] = values["amount"].replace(",", "")
                if not re.fullmatch(r"-?\d+(\.\d+)?", values["amount"]):
                    # A comma before two digits is almost certainly a decimal comma.
                    hint = (", or add --decimal-comma for amounts like 1.234,50"
                            if re.search(r",\d{1,2}$", values["amount"]) else "")
                    raise ValueError(f"amount {values['amount']!r}; write it like 1234.50{hint}")
                currency = (raw[headers["currency"]] or "") if "currency" in headers else ""
                if not date_format and re.fullmatch(r"\d{1,2}([-/.])\d{1,2}\1\d{4}", values["date"]):
                    mark = re.search(r"\D", values["date"]).group()
                    raise ValueError(f"date {values['date']!r}; add --date-format %d{mark}%m{mark}%Y "
                                     f"(day first) or %m{mark}%d{mark}%Y (month first)")
                # Database and spreadsheet exports often add a time, which says nothing here.
                stamp = re.fullmatch(r"(\d{4}-\d{2}-\d{2})[ T]\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?", values["date"])
                if stamp and not date_format:
                    values["date"] = stamp[1]
                rows.append({**values, "file": str(path), "line": line,
                             "currency": _currency(currency),
                             "date": (datetime.strptime(values["date"], date_format).date()
                                      if date_format else date.fromisoformat(values["date"])),
                             "amount": Decimal(values["amount"])})
            except ValueError as error:
                raise ValueError(f"line {line}: {error}") from None
    return rows


def judge(a, b):
    """(confidence, reason) if the two rows look like one invoice, else None."""
    # 100 EUR and 100 USD are different money; a row without a currency matches either.
    if a.get("currency") and b.get("currency") and a["currency"] != b["currency"]:
        return None
    same_supplier = same_name(a["supplier"], b["supplier"])
    one, two = number_key(a["number"]), number_key(b["number"])
    if same_supplier and one and one == two:
        return "high", "same supplier, number and amount"
    if same_supplier and a["date"] == b["date"]:
        if _typo(one, two):
            return "high", "same supplier, date and amount; numbers differ by a typo"
        return "medium", "same supplier, date and amount"
    if same_supplier and _same_characters(a["number"], b["number"]):
        return "medium", "same supplier and amount; numbers differ only by spaces or punctuation"
    if same_supplier and _digits_only_match(one, two):
        return "medium", "same supplier and amount; one number lacks its prefix"
    if same_supplier and _look_alike(a["number"], b["number"]):
        return "medium", "same supplier and amount; numbers differ by O/0 or I/1"
    if not same_supplier and one and one == two and a["date"] == b["date"]:
        return "medium", "same number, date and amount under two supplier names"
    return None


def _candidates(group):
    """The pairs judge() can say yes to: one supplier, or one number and date.

    Comparing every invoice with every other one takes far too long when thousands
    share a price.
    """
    buckets = defaultdict(list)
    keys = []
    for i, r in enumerate(group):
        keys.append([("supplier", key) for key in name_keys(r["supplier"])])
        if number_key(r["number"]):
            keys[i].append(("number", number_key(r["number"]), r["date"]))
        for key in keys[i]:
            buckets[key].append(i)
    for i, a in enumerate(group):
        later = {j for key in keys[i] for j in buckets[key] if j > i}
        for j in sorted(later):
            yield a, group[j]


def find(rows):
    by_amount = defaultdict(list)
    for r in rows:
        by_amount[r["amount"]].append(r)
    found = []
    for amount, group in by_amount.items():
        # Nothing is paid for an invoice of zero, such as one fully covered by a deposit.
        if not amount:
            continue
        for a, b in _candidates(group):
            verdict = judge(a, b)
            if verdict:
                pair = sorted([a, b], key=lambda r: (supplier_key(r["supplier"]), r["date"]))
                found.append({"confidence": verdict[0], "reason": verdict[1],
                              "currency": a.get("currency") or b.get("currency") or "",
                              "files": [a["file"], b["file"]],
                              "lines": [a["line"], b["line"]], "amount": str(a["amount"]),
                              "numbers": [a["number"], b["number"]],
                              "suppliers": [supplier_key(r["supplier"]) for r in pair],
                              "dates": [r["date"].isoformat() for r in pair]})
                found[-1]["id"] = fingerprint(found[-1])
    return sorted(found, key=lambda f: (f["confidence"] != "high", f["files"], f["lines"]))


def mark_credited(found, rows):
    """Says when the supplier has sent a credit note for the same amount."""
    credits = [r for r in rows if r["amount"] < 0]
    names = {(r["file"], r["line"]): r["supplier"] for r in rows}
    for f in found:
        amount = Decimal(f["amount"])
        pair = [names[place] for place in zip(f["files"], f["lines"])]
        for credit in credits:
            if (amount > 0 and credit["amount"] == -amount
                    and (not credit.get("currency") or not f["currency"]
                         or credit["currency"] == f["currency"])
                    and any(same_name(credit["supplier"], name) for name in pair)):
                f["credit_note"] = {"file": credit["file"], "line": credit["line"],
                                    "number": credit["number"]}
                break
    return found


def paid_twice(pairs):
    """The money in the extra copies: an invoice entered three times is paid twice too often,
    although it makes three pairs."""
    # Each row points towards one row of its group, so joining two groups costs next to nothing.
    parent, amounts = {}, {}

    def root(row):
        while parent.setdefault(row, row) != row:
            parent[row] = parent[parent[row]]
            row = parent[row]
        return row

    for f in pairs:
        one, two = (root(row) for row in zip(f["files"], f["lines"]))
        parent[one] = two
        amounts[two] = Decimal(f["amount"])
    groups = Counter(root(row) for row in list(parent))
    return sum(amounts[top] * (size - 1) for top, size in groups.items())


def fingerprint(finding) -> str:
    """Names a pair by its contents, so it stays the same when lines move."""
    parts = sorted(number_key(n) for n in finding["numbers"])
    # 100, 100.0 and 100.00 are one amount, however the export writes it.
    amount = Decimal(finding["amount"])
    if amount == amount.quantize(Decimal("0.01")):
        amount = amount.quantize(Decimal("0.01"))
    text = "|".join([*finding["suppliers"], *parts, str(amount), *finding["dates"]])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def read_ignored(path):
    with open(path, encoding="utf-8-sig") as handle:
        # The report shows an ID in square brackets, and it is often pasted that way.
        return {line.split("#")[0].strip().strip("[]") for line in handle} - {""}


def add_ignored(path, found):
    """Add these pairs to an ignore file, with enough beside each ID to recognise it."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            before = handle.read()
    except FileNotFoundError:
        before = ""
    with open(path, "a", encoding="utf-8") as handle:
        if before and not before.endswith("\n"):
            handle.write("\n")
        for f in found:
            note = " ".join(f"{f['amount']} {f['numbers'][0]} and {f['numbers'][1]}".split())
            handle.write(f"{f['id']}  # {note}\n")


def _escape(text: str, is_property: bool = False) -> str:
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if is_property else text


def _expand(names, suffix: str):
    """Files as given, and every matching file inside any folder."""
    found = []
    for name in names:
        path = Path(name)
        if path.is_dir():
            inside = sorted(str(p) for p in path.rglob("*")
                            if p.suffix.lower() == suffix and p.is_file())
            if not inside:
                raise ValueError(f"no {suffix} files in {name}")
            found += inside
        else:
            found.append(name)
    return found


def _money(text):
    try:
        value = Decimal(text)
    except ArithmeticError:
        raise argparse.ArgumentTypeError(f"not an amount: {text}") from None
    if not value.is_finite():
        raise argparse.ArgumentTypeError(f"not an amount: {text}")
    return value


def markdown_table(header, rows):
    cell = lambda value: str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(map(cell, row)) + " |" for row in rows]
    return "\n".join(lines)


def reason_with_note(f):
    """The reason, and the credit note for those who only see a table or an annotation."""
    if "credit_note" not in f:
        return f["reason"]
    note = f["credit_note"]
    return (f"{f['reason']}; a credit note for this amount is on "
            f"{note['file']}:{note['line']}, check before acting")


def table_rows(found):
    return [[f["confidence"], f["amount"], f["currency"], reason_with_note(f),
             f"{f['files'][0]}:{f['lines'][0]}", f"{f['files'][1]}:{f['lines'][1]}", f["id"]]
            for f in found]


def safe_cell(value):
    """Excel runs a cell that starts with = + - or @ as a formula, so text is quoted."""
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r") and not re.fullmatch(r"-?\d+(\.\d+)?", text):
        return "'" + text
    return text


def write_csv(header, rows):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(header)
    writer.writerows([safe_cell(value) for value in row] for row in rows)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="dupepay", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("files", nargs="+",
                        help="CSV files (or folders) with supplier, number, date and amount")
    parser.add_argument("--new", action="append", default=[], metavar="FILE",
                        help="invoices about to be paid: report only pairs that involve one of them")
    parser.add_argument("--high-only", action="store_true")
    parser.add_argument("--min-amount", type=_money, default=Decimal(0),
                        help="only report duplicates of at least this amount")
    parser.add_argument("--decimal-comma", action="store_true",
                        help="amounts are written like 1.234,50")
    parser.add_argument("--date-format", metavar="FORMAT",
                        help="how dates are written, such as %%d/%%m/%%Y; YYYY-MM-DD if not given")
    parser.add_argument("--column", action="append", default=[], metavar="NAME=HEADER",
                        help="read a column from another header, such as amount=Total")
    parser.add_argument("--since", type=date.fromisoformat, metavar="YYYY-MM-DD",
                        help="only report pairs with an invoice from this day or later")
    parser.add_argument("--ignore-file", metavar="FILE",
                        help="IDs of pairs already checked and fine, one per line")
    parser.add_argument("--write-ignore", metavar="FILE",
                        help="add every reported pair to this ignore file, once you have checked them")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true")
    output.add_argument("--markdown", action="store_true", help="a table for approval notes")
    output.add_argument("--csv", action="store_true", help="for spreadsheets")
    output.add_argument("--github", action="store_true", help="GitHub Actions annotations")
    args = parser.parse_args(argv)
    rename = {}
    for pair in args.column:
        column, _, header = pair.partition("=")
        names = (*COLUMNS, "currency")
        if column not in names or not header:
            parser.error(f"--column wants NAME=HEADER, with NAME one of {', '.join(names)}")
        rename[column] = header.strip()
    rows, name = [], ""
    try:
        # Listed twice, a file would look like all its invoices are duplicates.
        files = {Path(f).resolve(): f for f in _expand(args.files, ".csv")}
        new = {Path(f).resolve(): f for f in _expand(args.new, ".csv")}
        # A new file that is also in the history folder is still read once.
        files = {**files, **{key: files.get(key, f) for key, f in new.items()}}
        fresh = {str(files[key]) for key in new}
        for name in files.values():
            rows += read(name, rename, args.decimal_comma, args.date_format)
    except UnicodeError:
        print(f"dupepay: {name}: the file is not UTF-8; in Excel, save it as 'CSV UTF-8'",
              file=sys.stderr)
        return 2
    except (OSError, ValueError, csv.Error) as error:
        print(f"dupepay: {name + ': ' if name else ''}{error}", file=sys.stderr)
        return 2
    try:
        ignored = read_ignored(args.ignore_file) if args.ignore_file else set()
    except (OSError, UnicodeError) as error:
        print(f"dupepay: {error}", file=sys.stderr)
        return 2
    found = [f for f in mark_credited(find(rows), rows) if f["id"] not in ignored
             and (not fresh or fresh & set(f["files"]))
             and (not args.high_only or f["confidence"] == "high")
             and abs(Decimal(f["amount"])) >= args.min_amount
             and (not args.since or max(f["dates"]) >= args.since.isoformat())]
    if args.write_ignore:
        target = Path(args.write_ignore).resolve()
        # Adding lines to an invoice file would spoil it.
        if target in files or target.suffix.lower() == ".csv":
            print("dupepay: --write-ignore wants a text file, not an invoice file", file=sys.stderr)
            return 2
        try:
            add_ignored(args.write_ignore, found)
        except (OSError, UnicodeError) as error:
            print(f"dupepay: {error}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps({"checked": len(rows), "duplicates": found}, indent=2))
    elif args.csv:
        write_csv(["confidence", "amount", "currency", "reason", "first", "second", "id"], table_rows(found))
    elif args.markdown:
        print(markdown_table(["confidence", "amount", "currency", "reason", "first", "second", "id"], table_rows(found)))
    else:
        for f in found:
            (first, second), (one, two) = f["files"], f["lines"]
            if args.github:
                level = "error" if f["confidence"] == "high" else "warning"
                text = f"{reason_with_note(f)}: {f['amount']}, also on {first} line {one}"
                print(f"::{level} file={_escape(second, True)},line={two},title=dupepay::"
                      f"{_escape(text)}")
            else:
                print(f"{f['confidence']:6}  {first}:{one} and {second}:{two}  "
                      f"{f['amount']}  {f['reason']}  [{f['id']}]")
                if "credit_note" in f:
                    note = f["credit_note"]
                    print(f"        a credit note for this amount is on "
                          f"{note['file']}:{note['line']}; check before acting")
        print(f"{len(found)} possible duplicate(s) in {len(rows)} invoice(s)")
        # A credit note entered twice is not money paid out.
        sure = [f for f in found if f["confidence"] == "high" and Decimal(f["amount"]) > 0]
        if sure:
            # Euros and dollars do not add up, so each currency has its own total.
            totals = [f"{paid_twice([f for f in sure if f['currency'] == code])} {code}".rstrip()
                      for code in sorted({f["currency"] for f in sure})]
            print(f"likely paid twice: {', '.join(totals)} "
                  f"across {len(sure)} high-confidence pair(s)")
    return 1 if found else 0


def run():
    """main(), but quiet when the reader of a pipe stops early, as `head` does."""
    # Redirected output on Windows cannot hold every letter that a name can.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        code = main()
        sys.stdout.flush()
        return code
    except BrokenPipeError:
        # Send what is still buffered nowhere, so that exiting stays quiet too.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 141


if __name__ == "__main__":
    sys.exit(run())
