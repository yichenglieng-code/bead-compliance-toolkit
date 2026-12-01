# What Wisconsin could know before two BEAD awards failed

Country Wireless reported its own audit difficulty to Wisconsin **118 days before its award was rescinded**. A public monitor reading that filing would give the state **zero additional days**. For Hilbert, a county discussed financing concerns **15 days before the PSC issued a bond warning**. The county discussion justified contacting the operator. It did not identify which contracts lacked bonds or establish when PSC staff first knew of the financing concerns. [Country filing](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=568243) · [Country decision](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=583254) · [Oconto minutes, §12.7](https://www.ocontocountywi.gov/AgendaCenter/ViewFile/Minutes/_09172026-1067) · [PSC bond warning](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=614152)

## Country Wireless

| Date on public record | What the agency and an outside reader could establish |
| --- | --- |
| July 10, 2025 | Participation was conditional on an independent FY2024 audit by December 1. A condition alone supplies no evidence that the carrier will miss it. [Conditional approval](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=553303) |
| November 20, 2025 | The provider told the PSC that it could not engage an auditor able to meet the deadline. This is the first evidenced obstacle used in the replay. [Provider filing](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=568243) |
| January 22–23, 2026 | A second request, dated January 21, entered the docket January 22. The next day PSC staff asked for the audit arrangements and obstacles. [Request](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=574162) · [PSC inquiry](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=574452) |
| March 11–18, 2026 | On March 11 the PSC set March 13 at 5 p.m. as the final deadline. On March 18 it confirmed the audit had not arrived, withdrew eligibility and rescinded the award. Silence in the public docket alone cannot establish whether a nonpublic submission was received. [Final extension](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=582666) · [Rescission](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=583254) |

June 18 was the public notice of the replacement awards. Timing a warning against that later publication would add 92 days after rescission. The agency had already granted three extensions. These records establish no cheaper executable alternative when the eligibility decision had to be made. [PSC replacement notice](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=594514)

## Hilbert Communications

Use all nine Hilbert projects classified as fixed wireless in the June roster. Apply two rules at the end of each date. The state baseline flags only projects the PSC named in its bond notice. A separate operator review flags the full roster when Oconto reports both an additional BEAD financing request and an audit-related concern about repayment. The latter would put nine projects in a review queue. These are retrospectively selected cases and rules. The labels measure inclusion in two specific termination letters. [June project roster](https://psc.wi.gov/Documents/broadband/BEADAwardSummary%28June%2017%2c%202026%29.xlsx)

| Available evidence | Days to October 27 | Fixed-wireless projects flagged | Named on October 27 | Named in November 3 revision |
| --- | ---: | ---: | ---: | ---: |
| September 17 county meeting, for a public observer attending | 40 | 9 | 5 of 9 | 6 of 9 |
| October 2 PSC bond warning, publicly filed | 25 | 5 | 5 of 5 | 5 of 5 |
| October 12 archived county packet, for an online monitor | 15 | 9 | 5 of 9 | 6 of 9 |

Minutes record members of the public attending September 17. The stand-alone minutes carry no verified original upload date. An archived October 12 agenda packet contains the same discussion, and its version history records the posting time. Accordingly the online county-source replay credits October 12, **ten days after the PSC’s named warning**. The attendee scenario credits September 17. Neither channel establishes an agency knowledge gap. [September minutes](https://www.ocontocountywi.gov/AgendaCenter/ViewFile/Minutes/_09172026-1067) · [Archived packet](https://www.ocontocountywi.gov/AgendaCenter/ViewFile/ArchivedAgenda/_10152026-1526) · [Packet version history](https://www.ocontocountywi.gov/AgendaCenter/PreviousVersions/_10152026-1068)

The October 2 notice identified 11 agreements across technologies with performance bonds due September 26 and allowed 15 business days to cure. The October 27 termination named the same 11 agreements. On November 3 the PSC added Brown/Oconto/Kewaunee. That letter repeats a different project's ID; its project name and $874,777 amount match the June roster's `41W003`. The five-project baseline misses this addition. The county-level rule also flags three projects outside both termination letters. Their later status would need separate evidence. The termination letters state no funds had been disbursed. Earlier alerts have no observed effect on payments or household service here. [October notice](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=614152) · [October decision](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=616397) · [November revision](https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid=617220)

## Reproduce

From this directory, use Python 3.11 or later. The default command is offline. Alerts use only dated input notices and the frozen roster. Later decisions are loaded after the alerts are produced. The optional check downloads and verifies each primary document against its recorded SHA-256. The county site's live version-history index is linked separately from the hashed, archived packet.

```sh
python3 wi_notice_replay.py
python3 -m unittest discover -p 'test_*.py'
python3 wi_notice_replay.py --check-sources
```
