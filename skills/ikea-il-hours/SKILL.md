---
name: ikea-il-hours
description: Opening hours for IKEA Israel's five branches. Says whether a branch is open now or on a given date, gives the week (Friday short day, closed Saturday), the restaurant/café/bistro hours, and warns when a Jewish holiday falls in the next 7 days. Use for "is IKEA open", "until when is Eshtaol open", "can we go Friday", or before suggesting a trip.
allowed-tools: Read, Bash(python3 *)
---

# Is the branch open?

```bash
python3 scripts/ikea_il.py hours                    # all five, today
python3 scripts/ikea_il.py hours 613                # Eshtaol; Hebrew name or city also work
python3 scripts/ikea_il.py hours אשתאול --date 2026-12-18
```

Source: `stores-detailed.json` (`hours.normal`, `hours.exceptions`, `hours.closed`, `extras.*`),
plus Hebcal (`i=on`, major holidays) for the next 7 days.

## Reading it

- `status`: `OPEN_DAY`, `CLOSED` (no hours for that weekday, or a closed date), or `EXCEPTION` (special hours; quote `exceptions_today`).
- `open_now`: only set for today, in Asia/Jerusalem time.
- `week` runs Sunday to Saturday. **Saturday has no entry: the stores are closed on Shabbat.** As of 2026-12-13 the
  week is Sun-Wed 10:00-20:00, Thu 10:00-22:00, Fri 09:00-13:30, the same at all five branches.
- `services`: the restaurant, café, bistro, Swedish food market and Småland hours, as IKEA's Hebrew prose
  ("עד חצי שעה לפני סגירת החנות" = until half an hour before the store closes). Translate it; don't paraphrase it into times IKEA didn't give.

## Traps

- **Holidays.** IKEA Israel closes on yom tov and runs short hours on erev chag. The feed's `exceptions` list is
  often empty until a few days before. If `warning` is set, say so and point to the branch page (`url` in `stores`)
  rather than promising the normal hours. If `holidays_checked` is false, say the holiday check didn't run.
- `hours.normal` was **empty** when this plugin was first mapped (2026-09-17), and the hours then existed only as
  Hebrew prose. It was populated by 2026-12-13. If it comes back empty again, fall back to `hours_text` in
  `ikea_il.py stores` and say the structured hours were missing.
- Friday closes at 13:30. A plan that "goes after lunch on Friday" is a closed store.
