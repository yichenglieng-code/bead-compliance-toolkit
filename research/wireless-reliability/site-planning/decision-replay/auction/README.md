# Screening rural broadband bids for delivery review

## Retrospective protocol

Decision date: December 7, 2020, when the FCC released Auction 904 results. The decision is which individual geographic bids to send for engineering and financing review, with capacity to review one in ten. A low ratio of assigned annual support to the FCC's original annual reserve price may indicate an unusually thin financing margin relative to the FCC benchmark. It can also reflect a genuinely efficient bidder. It never determines award eligibility.

Use the complete set of assigned individual census block group bids with a positive published reserve and location count. Exclude package bids because their public support is assigned jointly. The candidate rule selects the lowest support-to-reserve ratio. Compare with reviewing the lowest support per eligible location, reviewing the largest assigned support, and the expected yield of a uniform random review of the same size. Use the integer floor of ten percent of bids. Break ties by item ID, without using outcomes. Publish the number of tied bids at the cutoff.

Evaluate separately against two dated FCC notices, the July 26, 2021 default list (DA 21-910) and the December 2021 default list (DA 21-1582). Count exact individual bid area matches and verify the reported locations and ten-year support against the original auction results. Report split packages, unmatched or changed records separately. Report positives found in each review queue, coverage of named positives, yield, bidder concentration and state count. Every other bid has unknown disposition for this exercise. Report all comparisons, even if the rule loses. A favorable result is evidence of historically useful triage only. No record here measures what an FCC reviewer privately noticed, cancellations prevented, payments saved or connected subscribers.

This protocol was written before computing any queue's outcome counts. Researchers had seen the source formats and knew the broad auction history. The protocol and results are published together.

## Rule selected for later notices

With 5,280 reviews out of 52,809 standalone winning bids, the low-support-per-location benchmark matched 166 July and 191 December named defaults. Largest-award review matched 44 and 77. The proposed reserve-normalized rule matched 100 and 18. On these two lists the simpler per-location comparator did best.

Freeze the low-support-per-location ordering and the same 5,280 slots for an out-of-period check against four additional FCC default attachments identified before scoring them: DA 22-185, DA 22-483, DA 22-581 and DA 22-911. Compare with the same three baselines, report each notice, the union across all four and the largest original bidder's share. Call the rule consistently better than the largest-award comparator only if it finds more exact matches in *each* additional notice. Use the two 2021 lists to report previously named areas separately in the combined 2022 check. For a union sensitivity check, remove the original bidder contributing the most per-location hits from the outcome counts for every method, leaving the budget and original queues fixed. Do not change the rule after this check or use the presence of a public review flag to imply a missed agency finding.

## Results from the four later notices

The fixed queue covers 5,280 of 52,809 individual winning bids. It uses only the two 2020 auction tables. Among 650 distinct areas subsequently named in these four default lists and exactly matched to the 2020 scope and support, the per-location rule selected **247 (38.0%)**, across **21 states and nine original winning bidders**. The largest-award rule found 28 (4.3%). Uniform sampling at the same budget would find 65 on average. The per-location rule found more cases than largest-award review on each list, including a small May list with only three hits. The four lists had zero exact area overlap with the two development lists. These six notices form a documented sample of releases, not a complete disposition history.

| FCC default attachment and printed date | Exact single-area matches | Lowest annual support per location | Lowest share of reserve | Largest total support | Expected under random review |
| --- | ---: | ---: | ---: | ---: | ---: |
| [DA 22-185, Mar 10](https://docs.fcc.gov/public/attachments/DA-22-185A3.txt) | 213 | 66 | 49 | 7 | 21.3 |
| [DA 22-483, May 3](https://docs.fcc.gov/public/attachments/DA-22-483A3.txt) | 337 | 159 | 157 | 16 | 33.7 |
| [DA 22-581, May 25](https://docs.fcc.gov/public/attachments/DA-22-581A3.txt) | 27 | 3 | 4 | 0 | 2.7 |
| [DA 22-911, Aug 31](https://docs.fcc.gov/public/attachments/DA-22-911A3.txt) | 73 | 19 | 18 | 5 | 7.3 |
| Distinct matches across the four lists | **650** | **247** | **228** | **28** | **65.0** |

**What the queue buys a reviewer.** If the goal is to review as many subsequently named areas as possible, the per-location queue found 247 compared with 28. Those matched areas originally included 46,134 and 12,355 planned locations, respectively. If the goal is to review as many public dollars as possible, the ordering reverses: the matched areas represent $267,146 versus $3,316,382 of original annual assigned support. Those amounts describe the auction assignments. No budget or payment was changed by this research. After removing from the outcome counts the original bidder contributing the most per-location hits, the comparison was 145 versus 27 in the same frozen queues. The bidder was removed only for this sensitivity analysis.

**What we still cannot infer.** Only 4.68% of bids in the selected queue appeared in these four notices. Other bids have unknown disposition in this evaluation. Original winners may assign bids to affiliated applicants, and multiple areas of one winner move together. One winner accounts for 102 of the 247 hits. These sources do not identify what reviewers already knew, physical delivery failures, realized savings, take-up, or whether extra review would have changed a decision. Researchers selected the per-location rule after the 2021 comparison and committed its follow-up protocol before calculating these 2022 scores. The notices themselves were already public. These data support using the queue to choose cases for human review, not rejecting a bid or pricing retail service. [FCC auction results and public release date](https://docs.fcc.gov/public/attachments/DA-20-1422A1.pdf) · [FCC auction data](https://auctiondata.fcc.gov/public/projects/auction904) · [July 2021 defaults](https://docs.fcc.gov/public/attachments/DA-21-910A2.txt) · [December 2021 defaults](https://docs.fcc.gov/public/attachments/DA-21-1582A3.txt) · [All counts, exclusions and sensitivities](results.json)

## Reproduce or run on another portfolio

From this directory, use Python 3.11+ and curl. The first command reads **only** the 2020 inputs and can be run before downloading any outcomes. The evaluator downloads the six later attachments and checks all files against their pinned SHA-256 digests. Later runs can omit `--fetch`.

```sh
python3 auction_replay.py screen /tmp/fcc-904-replay --fetch > /tmp/queues-2020.json
python3 auction_replay.py evaluate /tmp/fcc-904-replay --fetch > /tmp/evaluation.json
cmp /tmp/evaluation.json results.json
python3 -m unittest discover -p 'test_auction_*.py'
```

The reusable command takes a frozen CSV containing one row per bid and the exact header below. Use one program, funding basis and support term per input. Supply the document's availability date and a reference the reviewer can inspect. The command ignores future rows, rejects duplicate bids, orders fractional support per planned location without rounding, and returns the original quoted terms and sources. It assumes the caller has checked each source and the definition of a planned location. Use the separate same-service planner to compare executable alternatives; a place in the review queue alone cannot establish a price difference.

```text
bid_id,available_on,planned_locations,public_support_usd,comparison_group,source_ref
```

```sh
python3 review_queue.py published-bids.csv --as-of 2020-12-07 --limit 100
```
