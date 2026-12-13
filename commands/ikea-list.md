---
description: Build a printable IKEA Israel shopping list for one branch (prices, stock, aisle-bin)
argument-hint: <items or list file> <branch>
---

Use the `ikea-il-shopping-list` skill. Resolve every item to an exact article number with
`ikea-il-search` first, write the CSV, build for the branch in $ARGUMENTS with `--pdf`,
and report the total, `all_in_stock` and any problem lines before handing over the PDF.
