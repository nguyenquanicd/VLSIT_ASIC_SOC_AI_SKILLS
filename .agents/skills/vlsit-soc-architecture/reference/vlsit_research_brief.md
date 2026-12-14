# Research brief for subagents

Use this file in step 4. It holds the brief each research subagent gets, the source quality criteria and the columns the research report expects.

## How to split the work

Run the subagents in parallel, each with a narrow, separate scope, so that the results do not overlap:

| Subagent | Scope | Target count |
|---|---|---|
| Commercial A | The application's leading vendors (the 3 to 5 with the largest share) | 5 or more SoCs |
| Commercial B | Challenger and regional vendors of the same application | 5 or more SoCs |
| Innovation A | ISSCC, VLSI Symposium, JSSC, CICC papers of the last 5 years on the application | 5 or more samples |
| Innovation B | Hot Chips talks, research test chips, open-source silicon and university tape-outs | 5 or more samples |

Merge the four results yourself, remove duplicates and check that each list still holds at least 10 entries. When a list is short, run one more subagent on the gap; do not pad the list.

## Brief to give each subagent

> Goal: find {N} {commercial SoCs | innovation samples} for {application}, {scope line from the table}.
> For a commercial SoC: vendor, part number, year of release, process node, CPU cores and clock, accelerators, memory interface, key interfaces, power or package, and the URL of the datasheet or product brief. It must be on sale now (a product page or a distributor listing proves it).
> For an innovation sample: venue and year, title, group, process, the idea in one sentence, the measured result, and the URL or DOI.
> Rules: give a source for every number; write "not stated" instead of guessing; do not use forums, social media or AI-generated summaries as sources; report what you could not open.
> Return a Markdown table with the columns listed below, then the list of sources.

## Source quality

| Accept | Accept with a note | Reject |
|---|---|---|
| Vendor datasheet, product brief, reference manual | Press release, trade press article quoting the vendor | Forum post, social media, wiki without references |
| Peer-reviewed paper, conference proceedings, Hot Chips slides | Teardown report, benchmark site | AI-generated summary, unsourced blog |
| Distributor listing (proof of availability) | Preprint not yet reviewed | A page that cannot be opened |

## Report columns

- Commercial: `#`, Vendor, Part, Year, Process, CPU, Accelerators, Memory interface, Key IO, Power / package, Source.
- Innovation: `#`, Venue / group, Title or chip, Year, Process, Idea, Measured result, Idea taken, Source.

Number commercial entries C1, C2, ... and innovation entries N1, N2, ...; number the sources S1, S2, ... and cite them as `[S1]` so that the architecture JSON can point to them (`"source": "C3 [S4]"`).
