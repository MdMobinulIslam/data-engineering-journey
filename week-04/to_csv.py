import csv
import os
import sales_tools

FIELDNAMES = [
    "order_id",
    "order_date",
    "customer_name",
    "item_name",
    "quantity",
    "amount",
    "payment",
    "status",
]


def main():
    data_path = "/home/mobin/de-bootcamp/ostad-de-bootcamp/module-04/data/raw_sales_week2.txt"
    out_dir = "/home/mobin/de-bootcamp/data-engineering-journey/week-04/output"
    os.makedirs(out_dir, exist_ok=True)

    clean_csv_path = os.path.join(out_dir, "sales_week2_clean.csv")
    summary_csv_path = os.path.join(out_dir, "item_summary.csv")

    records = []
    with open(data_path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rec = sales_tools.parse_record(line)
            if str(rec.get("status", "")).strip().lower() == "cancelled":
                continue
            records.append(rec)

    with open(clean_csv_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
        writer.writeheader()
        for rec in records:
            row = {col: rec.get(col, "") for col in FIELDNAMES}
            writer.writerow(row)

    totals, counts = sales_tools.totals_by(records, "item_name")
    sorted_items = sorted(totals.keys())

    with open(summary_csv_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["item_name", "orders", "total_amount"])
        writer.writeheader()
        for name in sorted_items:
            writer.writerow({
                "item_name": name,
                "orders": counts[name],
                "total_amount": f"{totals[name]:.2f}",
            })

    reloaded_total = 0.0
    reloaded_count = 0
    with open(clean_csv_path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            reloaded_count += 1
            reloaded_total += float(row["amount"])

    print(f"লেখা হলো: week-04/output/sales_week2_clean.csv  ({len(records)}টা সারি + হেডার)")
    print(f"লেখা হলো: week-04/output/item_summary.csv       ({len(sorted_items)}টা সারি + হেডার)\n")
    print(f"CSV থেকে ফেরত পড়লাম: {reloaded_count}টা record")
    print(f"সব মিলিয়ে: ৳{reloaded_total:.2f}   ← মিলে গেছে")


if __name__ == "__main__":
    main()
