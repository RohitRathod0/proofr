# Seed data verification, 7 Dec 2026

Every company and founder row was checked against public sources (company blogs and press releases, YC company pages, TechCrunch, Inc42, YourStory, Moneycontrol, Entrackr, investor portfolio pages) using web search. No LinkedIn, Tracxn or Crunchbase pages were scraped; where a search result was an aggregator profile, it was used only as a pointer and the fact was taken from a primary source, or marked unconfirmed.

Each row now carries `verified=yes`, `checked_on`, the source URLs used, and a `verification_notes` column saying what changed. Fields that the sources did not mention (for example a founder's college when no source states it) were kept as recorded and are not claimed as verified.

## Summary

- Companies: 30. Founders: 64 (was 61: 1 removed, 2 replaced, 5 added).
- **Removed:** Rocket (rocket.new), which announced it is shutting down on 31 Dec 2026. Replaced by **Mem0** (memory layer for AI agents, Series A 2025).
- **Removed:** "Sawan Gupta", listed as Middleware's CTO; no source names this person.
- **Added co-founders named in sources:** Ankit Agarwal (Topmate), Pratik Daudkhane (Decentro), Nikhil Bhawsinka and Srijan Nagar (FinBox).
- **Wrong name fixed:** Dashtoon's COO is Lalith **Gudipati**, not "Gannavarapu".
- **Roles swapped back:** Plane (CEO Vamsi Kurama, COO Vihar Kurama), Fibr AI (CEO Ankur Goyal), Dashtoon (CEO Sanidhya Narain, CTO Soumyadeep Mukherjee).
- **Funding stage or year was wrong for 19 of the 29 kept companies**, mostly because rounds happened after the original notes (Portkey, Simplismart, Smallest.ai, Sarvam, Gnani, Decentro, FinBox, Fibr, Bolna, Dashtoon) or a round never happened (SigNoz and Plane have no Series A).
- **No longer early stage:** Emergent (Series C, $1.5B, Jul 2026) and Neysa (Blackstone majority, Feb 2026). Kept, but they fail the seed-to-Series-B criterion and lose the stage points in ranking.
- **Cities:** many of these companies are headquartered in San Francisco with an India team. `hq_city` now records only what a source confirms (for example `San Francisco / Bangalore`). Unstop is New Delhi (not Gurugram), FinBox is Bengaluru (not Pune), Middleware's India office is Ahmedabad.
- **New past-company and college facts** that now drive reason chips: Atomicwork (two Freshworks founding-team members), Bolna (IIT Delhi; Zomato, Atlassian), Simplismart (BITS Pilani), Smallest.ai (IIT Guwahati), SigNoz (IIT Madras/Microsoft, IIT Delhi/Citi), Murf (IIT Kharagpur), Pipeshift (Manipal), Mem0 (Paytm, Khatabook, Tesla).

## Fit criteria after the check

The six 0/1 criteria were recomputed from verified facts for stage (seed to Series B), recency (a round in 2025 or later, within 24 months) and location (Bangalore or Mumbai confirmed). Engineering footprint and hiring signal were kept as originally scored.

| Fit score (of 6) | Companies |
| --- | --- |
| 6 | 7: TrueFoundry, Simplismart, Bolna, Sarvam AI, Gnani.ai, Decentro, FinBox |
| 5 | 6: Composio, Portkey, Emergent, Smallest.ai, Keploy, Mem0 |
| 4 | 8: Maxim AI, Lyzr, SigNoz, Appsmith, Dashtoon, Neysa, Pipeshift, Fibr AI |
| 3 | 8: Atomicwork, Middleware, ToolJet, Plane, SuperTokens, Topmate, Unstop, Sprinto |
| 2 | 1: Murf AI |

9 companies now score below the plan's keep-threshold of 4. They stay in the sample (30 startups was the target, and the fit score is only a ranking tie-breaker), but they are the first candidates to swap out.

## Per-company changes

| Company | Stage, last round | HQ city | What changed |
| --- | --- | --- | --- |
| Composio | Series A, Series A (2025) | San Francisco | $25M Series A led by Lightspeed (Jul 2025). HQ San Francisco; India team city not confirmed. |
| Portkey | Series A, Series A (2026) | Bangalore | Was 'Seed (2023)'. $15M Series A led by Elevation Capital (Feb 2026). City not re-confirmed. |
| Maxim AI | Seed, Seed (2024) | San Francisco | $3M seed led by Elevation (Jun 2024). HQ San Francisco with offices in India (city not confirmed). |
| TrueFoundry | Series A, Series A (2025) | Bangalore | $19M Series A led by Intel Capital (Feb 2025). City not re-confirmed. |
| Simplismart | Series B, Series B (2026) | Bangalore | Was 'Series A (2024)'. $14M Series B led by DVC (Oct 2026). Bangalore confirmed. |
| Lyzr | Series A, Series A (2025) | Jersey City | $8M Series A (2025) confirmed on Lyzr's blog. An aggregator reports later 2026 rounds; not confirmed. HQ Jersey City, US. |
| Emergent | Series C, Series C (2026) | San Francisco / Bangalore | Was 'Series A (2025)'. $130M Series C (Jul 2026) at $1.5B; now outside the seed-to-Series-B criterion. |
| Bolna | Seed, Seed (2026) | Bangalore | $6.3M seed led by General Catalyst (Jan 2026). YC F25. Bangalore confirmed. |
| Smallest.ai | Series A, Series A (2026) | San Francisco | Was 'Seed (2024)'. $13M Series A led by Seligman Ventures (Jul 2026). HQ San Francisco; India city not confirmed. |
| Sarvam AI | Series B, Series B (2026) | Bangalore | Was 'Series A (2023)'. $234M first close of a $300M Series B (Jun 2026) at $1.5B. Bangalore confirmed. |
| Gnani.ai | Series B, Series B (2026) | Bangalore | Was 'Series B (2022)'. $10M Series B led by Aavishkaar Capital (Mar 2026). Bangalore confirmed. |
| Atomicwork | Series A, Series A (2025) | San Francisco | $25M Series A led by Khosla and Z47 (Jan 2025). HQ San Francisco, offices in India and Singapore. |
| Keploy | Seed, Strategic (2026) | Bangalore | Was 'Seed (2023)'. ~$1M seed (2022); Flipkart Ventures investment (Sep 2026, undisclosed). Bangalore confirmed. |
| SigNoz | Seed, Seed (2023) | Bangalore | Was 'Series A (2024)'; no Series A found. $6.5M seed led by SignalFire (Sep 2023). YC W21. |
| Middleware | Seed, Seed (2023) | San Francisco / Ahmedabad | $6.5M seed led by 8VC (Aug 2023). India office is Ahmedabad, not Bangalore. Co-founder 'Sawan Gupta' not found in any source; removed. |
| Appsmith | Series B, Series B (2022) | Bangalore | $41M Series B led by Insight Partners (Jun 2022). Gharpay link confirmed. City not re-confirmed. |
| ToolJet | Series A, Series A (2023) | San Francisco | Was 'Series A (2022)'. $4.6M pre-Series A (Feb 2023) then M12/GitHub (Jul 2023). US-incorporated; team mostly in India (city not confirmed). |
| Plane | Seed, Seed (2024) | Hyderabad | Was 'Series A (2024)'. $4M seed from OSS Capital. CEO is Vamsi Kurama, COO Vihar Kurama (roles were swapped). |
| SuperTokens | Seed, Seed (2023) | San Francisco | Was 'Seed (2021)'. Raised more seed capital Dec 2023. YC S20, HQ San Francisco. |
| Dashtoon | Series A, Series A (2025) | San Francisco / Bangalore | $13M Series A for parent Dashverse led by Peak XV (Aug 2025). CEO Sanidhya Narain, CTO Soumyadeep Mukherjee, COO Lalith Gudipati (name and roles corrected). |
| Topmate | Seed, Seed (2024) | Bangalore | Was 'Seed (2022)'. $750k seed (2022, India Quotient), $6M round led by VestedVC (Aug 2024). Co-founder Ankit Agarwal added. |
| Unstop | Seed, Seed (2023) | New Delhi | Was 'Pre-Series A (2022)', Gurugram. First round $5M led by Mynavi (Aug 2023); recorded as early stage. HQ New Delhi. |
| Decentro | Series B, Series B (2025) | Bangalore | Was 'Series A (2021)'. Rs 30 crore Series B led by Info Edge Ventures (Jun 2025). Co-founder Pratik Daudkhane added. Bangalore confirmed. |
| Neysa | Growth, Blackstone-led growth (2026) | Mumbai | Was 'Funded (2024)'. Blackstone-led $600M equity, majority stake (Feb 2026); no longer early stage. Mumbai confirmed. |
| Murf AI | Series A, Series A (2022) | San Francisco | $10M Series A led by Matrix Partners India (Sep 2022). Founders IIT Kharagpur. HQ San Francisco; India city not confirmed. |
| Mem0 | Series A, Series A (2025) | San Francisco | Replaces Rocket (rocket.new), which announced it is shutting down on 31 Dec 2026. $24M across seed and Series A (Oct 2025). HQ San Francisco; ~40% of team in India. |
| Pipeshift | Seed, Seed (2025) | San Francisco | $2.5M seed led by YC and SenseAI (Jan 2025). Founders met at Manipal Institute of Technology. HQ San Francisco. |
| Sprinto | Series B, Series B (2024) | Bangalore | $20M Series B led by Accel (Apr 2024). RecruiterBox link confirmed. City not re-confirmed. |
| FinBox | Series B, Series B (2025) | Bangalore | Was 'Series A (verify)', Pune. $40M Series B led by WestBridge (Sep 2025). HQ Bengaluru. Four co-founders; two added. |
| Fibr AI | Seed, Seed (2026) | San Francisco / Bangalore | Was 'Seed (2024)'. $5.7M seed led by Accel (Feb 2026). CEO is Ankur Goyal (roles were swapped). Bangalore office confirmed. |
