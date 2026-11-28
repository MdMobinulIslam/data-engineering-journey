import json
import os
import sales_tools


def main():
    data_path = "/home/mobin/de-bootcamp/ostad-de-bootcamp/module-04/data/raw_sales_week2.txt"
    out_dir = "/home/mobin/de-bootcamp/data-engineering-journey/week-04/output"
    os.makedirs(out_dir, exist_ok=True)
    json_path = os.path.join(out_dir, "report_week2.json")

    total_lines = 0
    cancelled = 0
    records = []

    with open(data_path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            total_lines += 1
            rec = sales_tools.parse_record(line)
            if str(rec.get("status", "")).strip().lower() == "cancelled":
                cancelled += 1
                continue
            records.append(rec)

    item_totals, item_counts = sales_tools.totals_by(records, "item_name")
    date_totals, _ = sales_tools.totals_by(records, "order_date")

    top_name, top_amount = max(item_totals.items(), key=lambda x: x[1])
    grand_total = round(sum(item_totals.values()), 2)

    report = {
        "company": "ThelaGari",
        "week": "2026-10-12 → 2026-10-18",
        "counted": len(records),
        "cancelled": cancelled,
        "grand_total": grand_total,
        "top_item": {
            "item_name": top_name,
            "orders": item_counts[top_name],
            "total_amount": round(top_amount, 2),
        },
        "by_item": {k: round(v, 2) for k, v in sorted(item_totals.items())},
        "by_date": {k: round(v, 2) for k, v in sorted(date_totals.items())},
    }

    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    with open(json_path, "r", encoding="utf-8") as fh:
        loaded = json.load(fh)

    print(type(loaded["grand_total"]))
    print(loaded["top_item"]["item_name"])


if __name__ == "__main__":
    main()
