<!-- Made from https://commonnoise.org/evidence/ by make_md.py -->

# What we know so far

The Global Consciousness Project (GCP) reported that random generators around the world shift during big shared events. We re-analysed its public data. In the 421 time windows that project chose, the generators agree with each other slightly more than chance predicts. In six sets of windows chosen by other rules, 3,054 in all, they don’t.

**We don’t know why.** This is our own re-analysis of someone else’s data. It hasn’t been peer reviewed, and it isn’t a fresh test of the GCP’s claim, because it uses the same machines and the same seconds. No data from Common Noise is involved. The network has no results.

## The numbers

Combined score for each set of windows (Stouffer Z). The shaded band, −2 to +2, is where scores usually land when nothing is going on.

| What chose the windows | Windows | Score | Average per window | Score on controls | Below the GCP’s? (p) |
|---|---|---|---|---|---|
| **The Global Consciousness Project** Its own formal events, 1998 to 2015 | 421 | +5.82 | +0.284 | +0.26 | – |
| **Earthquakes, then English Wikipedia** Magnitude 7+ earthquakes to 2015, then the biggest hourly surges in English Wikipedia reading, 2016 to 2025 | 446 | −1.71 | −0.081 | +0.08 / −2.26 | < .0001 |
| **Market events** US interest-rate announcements, US inflation releases, and official trading halts, outages and flash crashes | 529 | −0.09 | −0.004 | +1.12 | < .0001 |
| **Online news tone** Sharp drops in the tone of worldwide online news, 2016 to 2022 | 562 | −0.31 | −0.013 | −0.14 | < .0001 |
| **US TV “breaking news”** Surges in how often national TV news said “breaking news”, 2009 to 2024 | 554 | −0.59 | −0.025 | +0.19 | < .0001 |
| **UK power surges** Sudden jumps in Great Britain’s electricity demand, as when millions of kettles go on after a broadcast, 2001 to 2024 | 585 | +0.01 | +0.000 | +1.24 | < .0001 |
| **Worldwide Wikipedia** Surges in reading across all of Wikipedia and its sister sites, 2015 to 2025 | 378 | −0.52 | −0.027 | −0.69 | < .0001 |

The GCP’s excess is in both halves of its record: 4.74 for events up to December 2008 and 3.50 after. The second row pools two sets that were tested separately, each with its own controls.

## How the score is made
1. **Data.** The GCP’s generators each counted ones in 200 random bits, every second. We used the public second-by-second files.
2. **One window.** For every pair of generators, we measured how closely their counts moved together inside the window, after removing each one’s own average. Adding up the pairs gives one Z score for the window. A window needed at least 45 usable pairs.
3. **One set.** The window scores are added and divided by the square root of how many there are. Every window counts once, however long it is.
4. **Controls.** Each window was compared with the same clock time one and two weeks before and after. If the controls had scored beyond ±3, the set would have been called unreadable.
5. **Reading.** The rule was fixed before each run. A set counted as “not showing the shift” only if its score stayed under the cutoff of about 2 and its average was clearly below the GCP’s.

Of the GCP’s 511 listed events, 421 had a single clear time window, were marked as included, used the matching kind of test, didn’t overlap another event and had enough working generators. Windows in the other sets that touched a GCP event were left out. They last between 2 and 6 hours, fixed by rule.

## Three more checks on the GCP’s own events

**Attention.** If shared attention caused the shift, events that held more of the world’s attention should show more of it. AI models rated the 421 events from 1 to 5. The slope was +0.002 (p = .48).

**Surprise.** Unexpected events might matter more than planned ones. The slope was −0.037 (p = .77).

These two checks could have seen a strong link, where high-rated events had about twice the average shift. Neither can rule out a weak one.

**Window shape.** We also checked whether the shift depends on windows with unusual start times or lengths. It doesn’t: the 244 windows with a whole-hour start and a common round length show it on their own (+3.99), and the other 177 show it about equally (+4.30). So adjusting the window edges isn’t the main source. How events were chosen is still a possible explanation.

## What could explain this
- **The way windows were chosen.** The GCP says it fixed each event’s time and test before looking at the data. We have no evidence otherwise, and this isn’t an accusation. But small choices about which events to include, and when they start and stop, can produce a shift without anyone meaning to.
- **The GCP picked better.** People may have chosen events that matter in a way our rules miss, with windows shaped to fit each one.
- **Something about the test itself.** One of the project’s own analysts [argued in 2017](https://doi.org/10.1016/j.explore.2016.12.003) for an effect tied to the goal of the experiment, and not to a worldwide response.
- **Luck.** A score of 5.8 is very unlikely by luck alone.

This analysis can’t tell the first three apart. A new network can, if its windows are published before the data exists.

## Limits
- **A small shift could be hiding.** Pooling the six sets gives an average of −0.023 per window, with a 95% range of −0.058 to +0.013. The top of that range is about 5% of the GCP’s +0.284. We chose to pool them after seeing the results, so treat it as a summary and not a test.
- **The sets aren’t fully separate.** They use the same generators, and some windows overlap. For five of the sets we also left out windows that touch an earlier set, and the scores stayed between −0.44 and +0.25.
- **The network shrank.** Later windows have fewer working generators, so they carry less information.
- **One set of controls was low.** The controls for the English Wikipedia windows scored −2.26. That is inside the limit of 3 set in advance, but it isn’t what we’d expect.
- **One date is probably wrong.** The GCP’s list dates its “Election 2010 Results” event to 2006. We used the date as listed, so one of the 421 windows is probably the wrong day. That could move the score by about 0.1.
- **We ran many studies.** These ten are part of a series of more than 40, most on the same data. The table has every set that was a main test of windows chosen by an outside rule. None of four smaller sets showed the GCP’s shift: 190 dates picked by an AI assistant (−0.42), 98 later earthquakes (−0.46), 96 dates the GCP often used, in years it skipped them (−2.02), and 13 jumps in news volume (+1.29). The −2.02 is just outside the usual range, but in the opposite direction.
- **You can’t check our dates yet.** Each plan was written and locked before its run, in a private repository. The fingerprints below let anyone match a plan if it’s published later. Until then, that order is our word.
- **AI did much of the work.** An AI agent, Claude, wrote the plans and code and ran the analyses under human direction.

## Fingerprints of the plans

| Study, and SHA-256 of its plan | Locked |
|---|---|
| The project’s own windows `b04e99f98801ebfc62142f3470c158b9c79ada35c850238e21ad4c72232ed24d` | 2026-11-07 |
| Earthquakes, then English Wikipedia `aaa9a636e5fa5b59f0b0bbd36a755a892a9097455cc88efd30471497590c6a8a` | 2026-11-09 |
| Market events `88a64601521034a628c87321cbbc5536c1085330b13cf75423b4666b9da726a7` | 2026-11-13 |
| Online news tone `114328e6082a3f49bc6d397a943b12992c81c5ff66fbf5d84a9b4bbc37ae1ef6` | 2026-11-16 |
| US TV “breaking news” `0559c7009974f6cb9814e8f9988eccf30ae22dd427a754ddd9c6e932ea00b278` | 2026-11-17 |
| UK power surges `1130fa451c92d159fc739c8034c423623e339b7102463fcfb3246c34030f5d78` | 2026-11-17 |
| Worldwide Wikipedia `57a5c7806263ffc513d7e25f3ad1e326561c1ece3face56826529badae86321a` | 2026-11-19 |
| Does it follow attention? `98d227acb722536c4e46d94425aecf02a8f025499f5c8344b6f81085c9e58f23` | 2026-11-09 |
| Does it follow surprise? `09f6c463a5c2125375d99fa6972146c0f602655f87679094804a49fb324a54ea` | 2026-12-26 |
| Does it depend on window shape? `d6549f51cf0d472f72b8aadd36668b3e7a483044432f445750816696ab0af0cf` | 2026-12-27 |

## Sources
- Global Consciousness Project: [data, event list and results](https://global-mind.org/), directed by Roger Nelson
- Nelson, R., & Bancel, P. (2011). Effects of mass consciousness: Changes in random data during global events. Explore, 7(6), 373–383. [doi.org/10.1016/j.explore.2011.08.003](https://doi.org/10.1016/j.explore.2011.08.003)
- Bancel, P. (2017). Searching for global consciousness: A 17-year exploration. Explore, 13(2), 94–101. [doi.org/10.1016/j.explore.2016.12.003](https://doi.org/10.1016/j.explore.2016.12.003)
- Windows: US Geological Survey, Wikimedia, the GDELT Project with the Internet Archive’s TV news archive, the US Federal Reserve, the US Bureau of Labor Statistics and financial regulators. Supported by National Energy SO Open Data.

Found a mistake? [Tell us.](https://github.com/mikeumus/common-noise/issues/new/choose)

Common Noise is not affiliated with or endorsed by the Global Consciousness Project, Meshtastic or MeshCore.
