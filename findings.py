import csv
import json
import math
from collections import defaultdict
from datetime import datetime
from statistics import median


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def parse_ts(s):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M", "%d %b %Y %I:%M %p"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            pass
    raise ValueError(f"Unparseable timestamp: {s}")


def norm_customer_id(s):
    digits = "".join(ch for ch in s if ch.isdigit())
    return "C" + digits.zfill(6)


def main():
    customers = read_csv("data/customers.csv")
    requests = read_csv("data/requests.csv")
    bookings = read_csv("data/bookings.csv")

    # 1. Identify test accounts (name starting with TEST)
    test_customers = {
        norm_customer_id(row["customer_id"])
        for row in customers
        if row["name"].strip().upper().startswith("TEST")
    }

    test_account_requests = sum(
        1 for row in requests if norm_customer_id(row["customer_id"]) in test_customers
    )

    # 2. Calculate duplicate_gap_p95_min
    cutoff = datetime(2026, 3, 18, 0, 0, 0)
    req_ts_by_id = {}
    for row in requests:
        req_ts_by_id[row["request_id"].strip()] = parse_ts(row["received_at"])

    gaps_min = []
    for row in requests:
        dup_of = row["dup_of"].strip()
        if not dup_of:
            continue
        cid = norm_customer_id(row["customer_id"])
        if cid in test_customers:
            continue
        received_dt = parse_ts(row["received_at"])
        if received_dt >= cutoff:
            continue
        orig_dt = req_ts_by_id.get(dup_of)
        if orig_dt is not None:
            diff_min = (received_dt - orig_dt).total_seconds() / 60.0
            gaps_min.append(diff_min)

    gaps_min.sort()
    count = len(gaps_min)
    idx = math.ceil(0.95 * count) - 1  # 1-based position ceil(0.95 * count)
    duplicate_gap_p95_min = round(gaps_min[idx])

    # 3. Detect slot_date unit change (minutes -> seconds) and compute urgent_breach_pct
    urgent_by_date = defaultdict(list)
    for row in bookings:
        if row["priority"].strip() == "urgent" and row["status"].strip() != "cancelled":
            urgent_by_date[row["slot_date"].strip()].append(float(row["first_response_min"]))

    # Find the first slot_date where median urgent first_response_min > 120 (switched from minutes to seconds)
    unit_change_date = None
    for d in sorted(urgent_by_date.keys()):
        if median(urgent_by_date[d]) > 120:
            unit_change_date = d
            break

    urgent_total = 0
    urgent_breaches = 0
    for row in bookings:
        if row["priority"].strip() == "urgent" and row["status"].strip() != "cancelled":
            urgent_total += 1
            val = float(row["first_response_min"])
            slot_date = row["slot_date"].strip()
            resp_min = (val / 60.0) if (unit_change_date and slot_date >= unit_change_date) else val
            if resp_min > 30.0:
                urgent_breaches += 1

    urgent_breach_pct = round((urgent_breaches / urgent_total) * 100.0, 1)

    findings = {
        "test_account_requests": test_account_requests,
        "duplicate_gap_p95_min": duplicate_gap_p95_min,
        "urgent_breach_pct": urgent_breach_pct,
    }

    with open("findings.json", "w", encoding="utf-8") as f:
        json.dump(findings, f, indent=2)
        f.write("\n")

    print(f"Detected unit_change_date: {unit_change_date}")
    print(json.dumps(findings, indent=2))


if __name__ == "__main__":
    main()
