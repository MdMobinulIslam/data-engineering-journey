import my_tools


def main():
    file_path = "/home/mobin/de-bootcamp/data-engineering-journey/week-03/data/raw_sales.txt"
    lines = my_tools.read_lines(file_path)

    bkash_count, bkash_total = 0, 0.0
    nagad_count, nagad_total = 0, 0.0
    card_count, card_total = 0, 0.0
    rocket_count, rocket_total = 0, 0.0
    cod_count, cod_total = 0, 0.0

    for line in lines:
        line = line.strip()
        if not line:
            continue

        parts = line.split(";")
        payment = parts[6].strip().lower()
        status = parts[7].strip().lower()

        if status == "cancelled":
            continue

        amount = my_tools.clean_amount(parts[5])

        if payment == "bkash":
            bkash_count += 1
            bkash_total += amount
        elif payment == "nagad":
            nagad_count += 1
            nagad_total += amount
        elif payment == "card":
            card_count += 1
            card_total += amount
        elif payment == "rocket":
            rocket_count += 1
            rocket_total += amount
        elif payment == "cash on delivery":
            cod_count += 1
            cod_total += amount

    grand_total = bkash_total + nagad_total + card_total + rocket_total + cod_total

    print("payment ধরে হিসাব (বাতিল বাদে)\n")
    print(f"bkash             {bkash_count}টা   {my_tools.taka(bkash_total)}")
    print(f"nagad             {nagad_count}টা   {my_tools.taka(nagad_total)}")
    print(f"card              {card_count}টা   {my_tools.taka(card_total)}")
    print(f"rocket            {rocket_count}টা   {my_tools.taka(rocket_total)}")
    print(f"cash on delivery  {cod_count}টা   {my_tools.taka(cod_total)}")
    print(f"\nসব মিলিয়ে: {my_tools.taka(grand_total)}")


if __name__ == "__main__":
    main()
