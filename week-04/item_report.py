import sales_tools


def main():
data_path = "/home/mobin/de-bootcamp/ostad-de-bootcamp/module-04/data/raw_sales_week2.txt"
with open(data_path, "r", encoding="utf-8") as fh:
    raw_lines = [line.strip() for line in fh if line.strip()]

total_lines = len(raw_lines)
cancelled_count = 0
records = []

for line in raw_lines:
    rec = sales_tools.parse_record(line)
    if str(rec.get("status", "")).strip().lower() == "cancelled":
        cancelled_count += 1
        continue
    records.append(rec)

totals, counts = sales_tools.totals_by(records, "item_name")
grand_total = sum(totals.values())
counted_orders = len(records)

top_name, top_amount = max(totals.items(), key=lambda x: x[1])
top_orders = counts[top_name]

print(f"মোট লাইন: {total_lines}টা  ·  বাতিল: {cancelled_count}টা  ·  হিসাবে: {counted_orders}টা\n")
print("পণ্য ধরে হিসাব")
for name in sorted(totals.keys()):
    print(f"   {name:<20} {counts[name]}টা   ৳{totals[name]:.2f}")
print(f"   {'সব মিলিয়ে':<20} {counted_orders}টা   ৳{grand_total:.2f}\n")
print(f"সবচেয়ে বেশি বিক্রি: {top_name} — ৳{top_amount:.2f} ({top_orders}টা অর্ডার)")


if __name__ == "__main__":
main()
