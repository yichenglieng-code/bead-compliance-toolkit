# Does the FCC award-review rule transfer to Wisconsin BEAD projects?

The low-award-per-location rule found **one named termination in 12 reviews**, against **two in 12** when reviewing the largest awards first. Among the 19 projects classified as fixed wireless, each rule had one review slot and found zero. The October and amended November letters concern the same recipient. This is a retrospective transfer stress test with known outcomes.

## Decision and records

Rank all 127 individual projects in the Wisconsin PSC's June 17, 2026 statewide award workbook by ascending BEAD award divided by planned locations, with exact rational arithmetic. The budget is the floor of 10% of the number of projects. The comparator ranks descending total BEAD award within the identical roster and budget. Both resolve ties lexicographically by official workbook project ID. The June 18 award notice linked the workbook. Neither financing notices nor subsequent decisions supply a ranking feature. [June project workbook](https://psc.wi.gov/Documents/broadband/BEADAwardSummary%28June%2017%2c%202026%29.xlsx) · [June 18 PSC notice](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=594514)

The project rows reconcile to 174,651 proposed locations and $703,910,859 of awards. They cover 28 named recipient entities and consist of 102 fiber, 19 fixed wireless, four LEO satellite and two mixed projects. The workbook includes three fiber projects with a published zero BEAD award. The statewide low-cost rule reviews all three. Every project has a positive planned location count. Review the separate fixed-wireless subset using the same ordering and budget formula. None of the four queue cutoffs falls in a tie.

| Statewide outcome document | Named projects / 127 | Low award per location / 12 reviews | Largest award / 12 reviews |
| --- | ---: | ---: | ---: |
| October 27 original termination | 11 | 1 | 2 |
| November 3 amended termination | 12 | 1 | 2 |

The lower-ratio queue finds **Bug Tussel Winnebago Fixed Wireless**. The largest-award queue finds **Bug Tussel Marathon Taylor Fiber** and **Bug Tussel Brown Oconto Fiber**. The locations are in Wisconsin. The comparison unit is a state project that may span multiple counties. An FCC geographic bid and an individual household are different units. [October 27 PSC decision, Table 1](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=616397) · [November 3 PSC decision, Table 1](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=617220)

| Fixed-wireless outcome document | Named projects / 19 | Low award per location / 1 review | Largest award / 1 review |
| --- | ---: | ---: | ---: |
| October 27 original termination | 5 | 0 | 0 |
| November 3 amended termination | 6 | 0 | 0 |

The single wireless review selects **Nsight Langlade Fixed Wireless** ($67,076 for 140 proposed locations) or **Bug Tussel Green Iowa Richland Fixed Wireless** ($4,329,788 for 3,588), respectively. Both projects fall outside both termination tables. All named projects belong to **Hilbert Communications LLC**, which operated as Bug Tussel. Each score counts only exact projects named in that letter. A different named project belonging to the same recipient earns no credit. The 115 projects absent from the amended statewide table and 13 absent from the amended wireless table have unknown delivery outcomes in this evaluation. The amended letter updates the same recipient’s terminated grant agreements after it failed to provide required performance bonds. Financing-document outcomes provide no household service or public saving measurement.

For each letter date, join using the June 17 snapshot, award recipient, exact project title and original award amount. Each letter row must resolve to exactly one June project, and two rows cannot claim the same June project. Retain the printed ID for reconciliation. On November 3 the letter uses W013 twice. The Brown Oconto Kewaunee wireless project's title and $874,777 distinguish its workbook ID W003 from Manitowoc Sheboygan W013. The extra November project missed both queues. [Full ordered project IDs, names, amounts, locations, scores and source hashes](results.json)

## Reproduce from this directory

Use Python 3.11 with the same PDF extractor as the parent award-verification tool. The script checks all three source-file hashes and the statewide workbook control totals before scoring. The source files can be cached outside the repository.

```sh
python3.11 -m venv /tmp/wi-transfer-env
/tmp/wi-transfer-env/bin/python -m pip install pypdf==6.1.3
mkdir -p /tmp/wi-transfer-inputs
curl -fsSL 'https://psc.wi.gov/Documents/broadband/BEADAwardSummary%28June%2017%2c%202026%29.xlsx' -o /tmp/wi-transfer-inputs/june.xlsx
curl -fsSL -A 'Mozilla/5.0' 'https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=616397' -o /tmp/wi-transfer-inputs/616397.pdf
curl -fsSL -A 'Mozilla/5.0' 'https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=617220' -o /tmp/wi-transfer-inputs/617220.pdf
/tmp/wi-transfer-env/bin/python transfer.py /tmp/wi-transfer-inputs/june.xlsx /tmp/wi-transfer-inputs > /tmp/wi-transfer-results.json
cmp /tmp/wi-transfer-results.json results.json
/tmp/wi-transfer-env/bin/python -m unittest -v test_transfer_study
```
