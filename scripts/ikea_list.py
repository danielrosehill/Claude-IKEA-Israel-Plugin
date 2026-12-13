#!/usr/bin/env python3
"""Printable IKEA Israel shopping list with live prices, stock and pick locations.

Input: a CSV (item,qty[,note]) or JSON list of {"item": ..., "qty": ..., "note": ...}.
"item" is an article number (dotted or plain). Names and prices come from the
search endpoint; stock, restocks and aisle/bin come from the availability API,
both through ikea_il.py, so the traps documented there apply here too.

    python3 scripts/ikea_list.py build list.csv --store 613 --out ~/ikea-list
    python3 scripts/ikea_list.py build list.json --store "ראשון לציון" --title "Living-room rails"

Writes <out>.json (the data) and <out>.typ (Typst source). With --pdf it also
runs `typst compile` if typst is on PATH. Standard library only.
"""

import argparse
import csv
import datetime
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ikea_il as ik  # noqa: E402


def read_items(path):
    rows = []
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for r in data:
            rows.append({"item": str(r["item"]), "qty": int(r.get("qty", 1)), "note": r.get("note", "")})
    else:
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if not (r.get("item") or "").strip():
                    continue
                rows.append({"item": r["item"].strip(), "qty": int(r.get("qty") or 1),
                             "note": (r.get("note") or "").strip()})
    for r in rows:
        r["item_no"] = ik.normalise_item_no(r["item"])
        if not r["item_no"]:
            ik.fail("BAD_ITEM", "Cannot parse an article number from %r" % r["item"])
    return rows


def lookup_product(item_no):
    """Search by article number returns the product card: name, type, measure, price."""
    url = "%s?q=%s&size=5" % (ik.SEARCH_BASE, urllib.parse.quote(item_no))
    data = ik.get_json(url)
    try:
        items = data["searchResultPage"]["products"]["main"]["items"]
    except (KeyError, TypeError):
        return None
    for it in items:
        p = it.get("product") or {}
        if p.get("itemNo") == item_no:
            return {
                "name": p.get("name"),
                "type_name": p.get("typeName"),
                "measure": ik.strip_bidi(p.get("itemMeasureReferenceText") or ""),
                "price": (p.get("salesPrice") or {}).get("numeral"),
                "url": p.get("pipUrl"),
            }
    return None


def resolve_store(stores, wanted):
    for code, meta in stores.items():
        if wanted in (code, meta["display_name"], meta["display_name_long"], meta["city"]):
            return meta
    ik.fail("UNKNOWN_STORE", "No IL store matches %r." % wanted,
            known=[{"code": c, "name": m["display_name"]} for c, m in stores.items()])


def build(args):
    rows = read_items(args.input)
    stores = ik.load_stores()
    store = resolve_store(stores, args.store)
    code = store["id"]

    item_nos = list(dict.fromkeys(r["item_no"] for r in rows))
    avail = {}
    locs = {}
    for i in range(0, len(item_nos), ik.MAX_ITEMS):
        data = ik.fetch_availability(item_nos[i:i + ik.MAX_ITEMS])
        for a in data.get("availabilities") or []:
            if a["classUnitKey"]["classUnitCode"] != code:
                continue
            av = (((a.get("buyingOption") or {}).get("cashCarry")) or {}).get("availability") or {}
            avail[a["itemKey"]["itemNo"]] = {
                "quantity": av.get("quantity"),
                "message_type": ((av.get("probability") or {}).get("thisDay") or {}).get("messageType"),
                "updated": av.get("updateDateTime"),
                "restocks": av.get("restocks") or [],
            }
        for sl in data.get("salesLocations") or []:
            if sl["classUnitKey"]["classUnitCode"] != code:
                continue
            locs[sl["itemKey"]["itemNo"]] = [{
                "division": l.get("division"),
                "aisle": (l.get("aisleAndBin") or {}).get("aisle"),
                "bin": (l.get("aisleAndBin") or {}).get("bin"),
            } for l in sl.get("salesLocations", [])]

    lines, total, problems = [], 0.0, []
    for r in rows:
        prod = lookup_product(r["item_no"]) or {}
        a = avail.get(r["item_no"], {})
        qty_store = a.get("quantity")
        if qty_store is None:
            status = "NO_DATA"
        elif qty_store >= r["qty"]:
            status = "OK"
        elif qty_store > 0:
            status = "SHORT"
        else:
            status = "OUT"
        if status != "OK":
            problems.append(r["item_no"])
        loc = locs.get(r["item_no"], [])
        loc_txt = ", ".join(
            ("%s-%s" % (l["aisle"], l["bin"])) if l.get("aisle")
            else {"MARKET_HALL": "Market hall", "FULL_SERVE": "Full-serve counter"}.get(l.get("division"), l.get("division") or "")
            for l in loc) or "market hall / ask"
        price = prod.get("price")
        line_total = round(price * r["qty"], 2) if price is not None else None
        if line_total is not None:
            total += line_total
        restock = ""
        if a.get("restocks"):
            rs = a["restocks"][0]
            restock = "%s–%s" % (rs.get("earliestDate", "?"), rs.get("latestDate", "?"))
        lines.append({
            "item_no": r["item_no"],
            "dotted": "%s.%s.%s" % (r["item_no"][:3], r["item_no"][3:6], r["item_no"][6:]),
            "name": prod.get("name"), "type_name": prod.get("type_name"), "measure": prod.get("measure"),
            "qty": r["qty"], "unit_price": price, "line_total": line_total,
            "store_qty": qty_store, "status": status, "location": loc_txt, "restock": restock,
            "stock_updated": a.get("updated"), "note": r["note"], "url": prod.get("url"),
        })

    out = {
        "title": args.title,
        "generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "store": {"code": code, "name": store["display_name"], "address": store["address"]},
        "lines": lines,
        "total_ils": round(total, 2),
        "all_in_stock": not problems,
        "problems": problems,
    }
    base = os.path.expanduser(args.out)
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(base + ".typ", "w", encoding="utf-8") as f:
        f.write(to_typst(out))
    result = {"json": base + ".json", "typ": base + ".typ", "total_ils": out["total_ils"],
              "all_in_stock": out["all_in_stock"], "problems": problems}
    if args.pdf:
        rc = os.system('typst compile "%s.typ" "%s.pdf" >/dev/null 2>&1' % (base, base))
        result["pdf"] = base + ".pdf" if rc == 0 else None
        if rc != 0:
            result["pdf_error"] = "typst not on PATH or compile failed; the .typ is still valid"
    print(json.dumps(result, ensure_ascii=False, indent=1))


def esc(s):
    s = "" if s is None else str(s)
    for ch in "\\#$*_`@<>[]":
        s = s.replace(ch, "\\" + ch)
    return s


STATUS = {"OK": "✓ in stock", "SHORT": "⚠ short", "OUT": "✗ out", "NO_DATA": "? no data"}


def to_typst(d):
    rows = []
    for l in d["lines"]:
        he = " ".join(x for x in [l["type_name"], l["measure"]] if x)
        label_typ = "*%s*" % esc(l["name"] or "") + (("\\ #text(dir: rtl)[%s]" % esc(he)) if he else "")
        stock = "%s (%s)" % (STATUS[l["status"]], l["store_qty"] if l["store_qty"] is not None else "–")
        if l["restock"]:
            stock += " · restock " + l["restock"]
        rows.append("[☐], [%s], [%s], [%d], [%s], [%s], [%s], [%s]," % (
            label_typ + (("\\ #text(size: 7pt, fill: gray)[%s]" % esc(l["note"])) if l["note"] else ""),
            esc(l["dotted"]), l["qty"],
            esc("₪%.2f" % l["unit_price"]) if l["unit_price"] is not None else "–",
            esc("₪%.2f" % l["line_total"]) if l["line_total"] is not None else "–",
            esc(l["location"]), esc(stock)))
    warn = "" if d["all_in_stock"] else (
        "#block(fill: rgb(\"#fdecea\"), inset: 6pt, radius: 3pt)[*Not all items are in stock at this branch.* "
        "Check the rows marked ⚠ or ✗ before you drive.]\n")
    return """#set page(paper: "a4", margin: 12mm)
#set text(font: ("Noto Sans", "Noto Sans Hebrew", "DejaVu Sans"), size: 9pt)
= %s
IKEA #text(dir: rtl)[%s] (#text(dir: rtl)[%s]) \\
Prices and stock checked %s (stock is per branch and can be a day old).
%s
#table(
  columns: (auto, 1fr, auto, auto, auto, auto, auto, auto),
  inset: 4pt, stroke: 0.4pt + gray,
  [], [*Item*], [*Article*], [*Qty*], [*Unit*], [*Line*], [*Aisle-bin*], [*Stock*],
%s
)
#align(right)[*Total: ₪%.2f*]
#text(size: 7pt, fill: gray)[Self-serve items show aisle-bin; others are collected in the market hall or at full-serve. Article numbers are what the checkout and the warehouse use.]
""" % (esc(d["title"]), esc(d["store"]["name"]), esc(d["store"]["address"] or ""), esc(d["generated"]),
       warn, "\n".join("  " + r for r in rows), d["total_ils"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build", help="build a shopping list for one branch")
    p.add_argument("input", help="CSV (item,qty,note) or JSON list")
    p.add_argument("--store", required=True, help="store code, Hebrew name or city")
    p.add_argument("--title", default="IKEA shopping list")
    p.add_argument("--out", default="ikea-shopping-list", help="output path without extension")
    p.add_argument("--pdf", action="store_true", help="also run `typst compile`")
    p.set_defaults(fn=build)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
