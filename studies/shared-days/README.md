# Do our devices agree more on days the world shares?

**The rules on this page were fixed on 27 December 2026, before the first day they cover.** That day is New Year: from 31 December 2026, 12:00 UTC, to 1 January 2027, 12:00 UTC. Nobody has looked at any results.

## The question

The Global Consciousness Project reported that its random generators agreed with each other slightly more during big shared events. In our re-analysis, the excess showed up only in the time windows that project chose. So we fix the days first, on our own devices, and count every one.

## The days

[The full list](registered/events/calendar_days.csv) has 116 days to the end of 2030: New Year, Lunar New Year, Eid, Easter, Diwali, Earth Day, solstices, national days of large countries and others. We chose the kinds of day by judgement, before there was any data. After that, fixed dates and calendar rules set every date.

Each is compared with the same day of the week, one and two weeks before and after, unless that is also on the list.

## The devices

A Flipper Zero and a small Linux computer. Each counts the ones in 200 random bits, every second. Another device can join later, but only for days that start at least 12 hours after we list it. Phones don't count.

## The test

1. For each day, we measure how closely the devices' counts rise and fall together, second by second.
2. **First look:** after 50 usable days, about autumn 2028. **Last look:** after 100 usable days, about mid-2030, or on 15 January 2031 with whatever there is.
3. We say **"our devices agree more on shared days"** only if the shared days pass a limit set in advance, and also beat their comparison days.
4. The same test runs on made-up counts that anyone can recompute. If that shows an effect, the test is broken and we report no result.

We tried the test on simulated data 2,000 times a case. With nothing there, it raised a false alarm on the shared days 2% of the time. It passed that first limit 79% of the time for an effect as large as the old project's, and 30% for one half that size. So it could easily miss a small effect.

## When something else happens that day

Big news and magnetic storms will land on some of these days. **We don't drop or move any day because of that.** Fixed rules mark those days, and their comparison days too:

- **Big news:** an hour with at least twice the usual number of news articles for that hour of the week, compared with the eight weeks before, in the GDELT news database.
- **Magnetic storm:** a Kp index of 7 or more.

We then repeat the test without the marked days, as a check. It can't replace the main result.

## Weak spots

- **Both devices are in one place.** They share power, temperature and radio surroundings, and holidays change a home's routine. A positive result would first send us looking for ordinary causes, and would need devices in other places.
- **The data is public as it's recorded.** Others can look early. We've promised not to, and you'd have to take our word for that.
- **Two devices are very few.** The old project had dozens, so finding nothing here wouldn't settle its result.
- After fixing the rules, we learned that [another re-analysis](https://github.com/GautamSharda/gcp-rng-audit) reports no effect at New Year in the old data. We changed nothing.

## What went wrong on the first day

**31 December 2026, written during the first window. We have not looked at any counts.**

The registered analysis uses only minutes whose clock is marked `synced`. Our program could check that on Linux, but not on a Mac. So every minute our Flipper had sent through a Mac, from 27 December on, said `unknown`, and the analysis would have skipped them all. We noticed at 18:30 UTC, six and a half hours into New Year, while checking the records for gaps.

- **The clock itself was right.** Three time servers put it within 0.01 seconds, and its largest correction in the last 12 hours was 0.005 seconds.
- **The fix.** The program now asks the Mac's own kernel whether the clock is set from the network. We restarted the recorder at 18:43 UTC, and again at 18:48 UTC with a more forgiving limit, because the first one could have failed after a few minutes without internet. Each restart lost about 30 seconds.
- **What we didn't touch.** The plan, its lists and its analysis code are unchanged. No old minute was relabelled, so the Flipper's minutes before 18:43 UTC won't count.
- **What it means for New Year.** The plan needs both devices to share half of the 24 hours. About 17 are still possible.

We had tested the analysis on made-up files that always said `synced`, so the test could never have shown this. That was our mistake. [`rehearsal.py`](rehearsal.py) now makes two years of records with realistic faults, including this one, and runs the registered analysis on them unchanged:

| Made-up world | What the study said at the end |
|---|---|
| Nothing there, five runs | "no excess" four times, and "raised, not specific" once, by luck |
| A strong shared signal on the listed days | "our devices agree more on shared days" |
| The same signal every day | "no reading" |

It also refused to look before May 2027, and with too few days.

**A weak spot this showed.** If both devices drift together every day, because they share a home, the test rarely claims an effect: 2% of simulated runs at most. But a daily swing of only about a quarter of a count in 200, shared by both, would usually end in "no reading". Devices in other places would help.

## Check the date yourself

The [`registered`](registered) folder holds the original files, unchanged. [The plan itself](registered/correlations/PREREGISTRATION-calendar.md) is written for specialists. It mentions other studies and files by number, and most of those aren't public yet.

The plan and both lists have [OpenTimestamps](https://opentimestamps.org/) proofs. Bitcoin block 981,811 confirms that they existed by 27 December 2026, 07:59 UTC, four days before the first day:

```bash
pip install opentimestamps-client
ots verify registered/correlations/PREREGISTRATION-calendar.md.ots
```

A full check needs a Bitcoin node. Without one, drop the file and its proof on [opentimestamps.org](https://opentimestamps.org/).

To try the test on made-up data, with Python and `numpy`:

```bash
python3 registered/correlations/analysis_calendar.py --selftest
```

If the plan ever changes, that will be a new study with a new date, and this page will stay.
