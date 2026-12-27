# P57: do our own devices agree more on the world's shared days? (registered 2026-12-27 UTC)

**Registered by** the author with the owner's approval (in chat, 2026-12-26 Pacific), given on condition that the calibration passes. The rules are those of draft 2 (`42d8de7`), unchanged. That draft replaced the first one of `8c42f0d`. Changed before any simulation: an exact list of days, a list of devices, an early look, and overlap marking (the owner's point). No agreement between devices has been computed.

## Why
P56 asked whether the GCP's excess also appears in occasions that come round again, and the old record was too small. This asks it forward, with the GCP's measure (200 bits a second, agreement between devices) on devices we run. The days are fixed now, so nobody can pick favourable ones, and every one counts.

## Windows
- `../events/calendar_days.csv`, built by `../events/build_calendar_days.js` from fixed dates and calendar rules, to the end of 2030: 116 windows. It holds the shared days most people would name, plus the national days of the nine most populous countries by the author's count. The choice is the author's, made before any data.
- Each is a UTC day. New Year runs from 31 December 12:00 to 1 January 12:00 UTC. Two occasions on one day make one window.
- Moon-dated holidays use calculated dates and aren't moved if a sighting differs.
- **Controls:** the same window 7 and 14 days before and after, if it touches no listed window.

## Devices
- `../events/calendar_nodes.csv` lists the nodes and when each counts from: the owner's Flipper Zero (`cn-7ee14923`) and Linux computer (`cn-63f969ed`). A node joins later only by a new line pushed to GitHub at least 12 hours before the first window it counts for. Phones don't count.
- A pair of nodes counts in a window if both have at least half its seconds in common.

## Measure
For each pair, the Pearson correlation of the two per-second counts over the seconds both have, as z = atanh(r) × sqrt(n − 3). A window's Z is the sum of its pairs' z over the square root of their number. A window with no usable pair is lost and listed.

## Tests
1. **Raised:** S = sum of Z / sqrt(N) over the shared days. One-sided, .025 in all over two looks (O'Brien-Fleming): above **2.797** at the first 50 usable windows, or above **1.977** at the last look.
2. **Specific (last look):** mean over days of (Z minus the mean Z of its controls), by swapping the day with its controls at random (10,000 times), one-sided, .025.
3. **Guards:** |S| below 3 over the controls, and |S| below 3 on the nodes' own control counts, which come from a public formula.

| Result | Reading |
|---|---|
| Raised and specific | **our devices agree more on shared days** |
| Raised only | **raised, not specific** |
| Not raised | **no excess at this size** |
| A guard trips | **no reading** |

If the first look crosses, the study still runs to the last look, and the first is reported as early.

## Overlapping world events
Big unplanned events will fall on some of these days, and on some controls. **Nothing is dropped or moved for that.** At each look, windows and controls are marked by fixed rules, blind to the devices:
- **News shock:** the window holds an hour that meets P36's rule (GDELT article volume at least twice normal for that hour of the week).
- **Magnetic storm:** Kp of 7 or more in the window.

The tests are then repeated without the marked windows and controls. That is a check on the main reading, and it can't replace it. P19's chosen windows use other streams and aren't affected.

## When to look
First look at 50 usable windows, and not before 2027-05-01 (about autumn 2028). Last look at 100 usable windows, or on 2031-01-15 with whatever there is. Until then only health is checked: minutes recorded, gaps, damaged records. **No agreement between nodes is computed.**

## Calibration needed before registering (real calendar, simulated output, 2,000 runs a case)
- No effect: "raised" at either look in at most .030 of runs, and "specific" in at most .032.
- The GCP's size (0.284 a window): "raised" in at least .75, and both tests in at least .55.
- The measuring code finds a planted shared signal in made-up device files, gives nothing without one, and ignores a window with too few shared seconds.

## Limits
- **Two devices in one home share power, temperature and radio surroundings,** and could agree for ordinary reasons. Holidays also change a household's routine, which the controls only partly cover. A positive would first be a reason to look for ordinary causes, and would need nodes in other places.
- Whether the excess would show in only two devices is unknown. The GCP had dozens.
- The nodes' records are public as they arrive, so other people can look early. We won't.
- A null says this form of the effect isn't seen in our devices. It doesn't settle the GCP's result.

## Calibration result (2,000 runs a case, `selftest-calendar.json`). All criteria met.
| True mean Z | Raised at the first look | Raised | Specific | Both | Guard |
|---|---|---|---|---|---|
| 0 | .003 | **.020** | **.019** | .010 | .002 |
| 0.142 | .046 | .304 | .235 | .193 | .004 |
| 0.284 (the GCP's size) | .200 | **.792** | .697 | **.673** | .003 |
| 0.4 | .523 | .985 | .946 | .945 | .003 |

- 100 windows, 365 controls, and none without a control.
- The code found a planted signal in made-up files (Z 14.2, expected 14.7), gave -0.9 without one, and ignored a window with too few shared seconds. After draft 2, a wrong field name in the look was fixed and the whole look was rehearsed on made-up values, before registration.
- An effect half the GCP's size would be missed about 70% of the time.
