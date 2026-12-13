---
name: ikea-il-shopping-list
description: Build a printable IKEA Israel shopping list (Typst/PDF) for one branch, with article numbers, live ILS prices, confirmed stock at that branch, aisle-bin pick locations and restock dates. Use when the user wants "a shopping list", "a list I can print", "what do I need to buy at IKEA and is it there", or before a trip to a specific branch.
allowed-tools: Read, Write, Bash(python3 *), Bash(typst *)
---

# Printable shopping list for one branch

## 1. Get article numbers

Use `ikea-il-search` first. A list built from range names alone is useless at the
warehouse: HULTARP is a rail, a hook, a container and a dish drainer. Pick the exact
article (8 digits, dotted or plain).

## 2. Write the input

CSV with a header, or a JSON list:

```csv
item,qty,note
20448773,2,HULTARP rail 80 cm black - living room
60383519,2,LACK wall shelf, oak effect
```

`note` is free text and is printed under the item. Use it for *why* (room, purpose),
so the list still makes sense in the shop.

## 3. Build

```bash
python3 scripts/ikea_list.py build list.csv --store 613 --title "Living-room rails" --out ~/ikea-list --pdf
```

- `--store`: code (`206 217 318 531 613`), Hebrew display name or city. See
  `ikea-il-branch-stock` for the 613 / אשתאול / הר טוב naming trap.
- Writes `<out>.json` (the data) and `<out>.typ` (Typst). `--pdf` runs
  `typst compile` if Typst is installed. If it isn't, hand over the `.typ` file,
  which compiles anywhere.
- Prints `all_in_stock` and `problems`. **Read them before reporting.** If any line is
  `SHORT`, `OUT` or `NO_DATA`, say so first and offer another branch:
  `python3 scripts/ikea_il.py stock <items…> --in-stock-only`.

## What each column means

| Column | Source | Notes |
|---|---|---|
| Item | search card `name` + `typeName` + measure | The Hebrew type and measure are on a second line, right-to-left |
| Article | `itemNo` | This is what the checkout and the warehouse use |
| Unit / Line | `salesPrice.numeral` | ILS incl. VAT, the regular price; Family/sale prices aren't applied |
| Aisle-bin | availability `salesLocations` | "Market hall" or "Full-serve counter" if the item isn't picked from the self-serve warehouse |
| Stock | branch `quantity` vs the quantity wanted | `✓` enough, `⚠` fewer than wanted, `✗` none, `?` no row for this branch. A restock window is shown when IKEA publishes one |

Stock is per branch, and the timestamp can be a day old (`stock_updated` in the JSON).
Say that on the list (the template already does) and never promise it will still be on the shelf.

## Traps

- `online_sellable: false` does **not** mean unavailable. Most IKEA Israel items are collect-only. The list ignores this flag.
- Stores that aren't in the directory (`STO/523` and others) never appear; the list only reads the branch asked for.
- An out-of-stock item still has an aisle-bin. The list shows both, because the location is where it *will* be.
