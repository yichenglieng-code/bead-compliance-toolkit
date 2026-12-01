# Can the cheaper offer actually deliver the same service?

**Othello, Washington.** Five contractors priced one county fiber-to-the-home construction specification on November 5, 2025. Blue Mountain submitted $4,749,057.35 and North Sky submitted $6,843,770.85, both including the tabulated 8% tax. On December 19 the county notified North Sky that it approved the second bid after it could not execute the first. The $2,094,713.50 difference is a real spread between construction bids. Claiming the county could have saved that amount would rely on a bid the county could not execute. [Bid tab and award documents, pp. 1–4](https://www.co.adams.wa.gov/DocumentCenter/View/2124/Bid-Tab-Fiber-to-Home-Phase-2-Request-for-Proposals-PDF)

| Decision date | Evidence available in the replay | Supported conclusion |
| --- | --- | --- |
| November 5, 2025 | Five named bids for the same schedule of construction quantities, with tax. | Compare submitted construction prices. Keep all bidders' eventual execution status unknown. |
| December 19, 2025 | County letter identifies the failed low bid and the approved second bid. The letter still asks North Sky to sign and return its contract and bond. | Exclude the unavailable offer when evaluating a purported cheaper alternative to the approved award. Payment and completed construction require further records. |
| January 6, 2026 | Staff report for this agenda date identifies Blue Mountain, the December 3 award letter, and the missing executed contract and bond. | Corroborates the reason. A proposed bid-bond claim is separate from any cash recovered. |

The tender covers labor, materials subject to exclusions, and construction. Separate ISPs hold the county's retail service agreements. The packet supplies neither matched residential location IDs and retail prices for two offers nor verified household performance and full-term public outlay. The replay tests one observed rejection of an unavailable alternative. Its inputs include the county's dated notice. It does not predict nonexecution at bid opening or measure an improvement over the county's decision. [County project and approved ISP list](https://www.co.adams.wa.gov/491/Adams-County-FTTH-Broadband-Project)

## Reproduce

From this directory, with Python 3.11 and curl:

```sh
curl -fLsS 'https://www.co.adams.wa.gov/DocumentCenter/View/2124/Bid-Tab-Fiber-to-Home-Phase-2-Request-for-Proposals-PDF' -o /tmp/adams-othello-phase2.pdf
python3.11 replay.py 2025-11-05 --source-pdf /tmp/adams-othello-phase2.pdf
python3.11 replay.py 2025-12-19 --source-pdf /tmp/adams-othello-phase2.pdf
python3.11 -m unittest -v test_replay
```

The county PDF SHA-256 is `075bda5ea23904dbffa0820d7cd9790392f67fa78d7453ebcabdf182dbdbd18f`. The replay verifies the bytes with `--source-pdf` and works offline from the included manual transcription. Audit the page 2 bid labels and final totals row, using the five bidder columns and omitting the sixth column headed “AVERAGE.” Page 4 records the award decision. Amounts in the replay output are integer cents. The date limits which recorded events enter the result. It represents the chronology stated in the documents, with no assumption about when the county uploaded the combined PDF.

## Other primary records screened

The review looked for competing bids open at the same decision date, matching exact residential locations, full-term public cost and equivalent service, including consumer price and deployment deadline. These records establish specific parts of that comparison.

| Record and date | Fields available | Remaining evidence for a household cost comparison |
| --- | --- | --- |
| Adams County, WA, Ritzville/Lind FTTH phase 1, August 27, 2024. [Construction bid tab](https://www.co.adams.wa.gov/DocumentCenter/View/380/Bid-Tab-Fiber-to-Home-Phase-1-Request-for-Proposals-PDF) | Bidder columns, common item quantities, tax and full construction bid. Lowest two submitted totals were $2,975,972.14 and $3,182,798.12. | The separate household retail offer, complete public lifecycle costs and each bidder's availability remain unverified. |
| Beloit, WI, November 21 bids and November 25, 2024 engineering memo, council packet pp. 42–45. [City public works packet](https://d3n9y02raazwpg.cloudfront.net/beloit/8b6b54f3-32d1-11ee-9e9a-0050569183fa-5ea5cf3c-e6a9-494d-84f3-f2db2dcab176-1732734515.pdf#page=44) | Eight actual fiber construction bids. Lowest two were $630,789.00 and $695,358.69. Memo identifies 11 civic facilities and separates change-order allowance. | Civic safety, housing-authority and library buildings are the named endpoints. This work package supplies no home-by-home retail offerings. |
| California CPUC, December 2025 project narrative, p. 9. [Project narrative](https://www.cpuc.ca.gov/-/media/cpuc-website/divisions/communications-division/documents/broadband-implementation-for-california/bead/final-proposal/appendix-a-final-proposal/draft-res-final-proposal/appendix-a--bead-final-proposal-project-narrative.pdf#page=9) · [Public award files](https://www.cpuc.ca.gov/industries-and-topics/internet-and-phone/broadband-implementation-for-california/bead-program/california-bead-final-proposal) | CPUC describes competing projects, requests for revised pricing and overlapping locations reassigned in negotiation. Public appendices include selected project and location records. | Need versioned offer-by-location rosters and final quotes from both competitors, plus retail, service and expiry terms. A general project-area match allows different location rosters. |
| Texas Comptroller, October 2025 final proposal, pp. 8–10. [State proposal](https://comptroller.texas.gov/programs/broadband/funding/bead/docs/BEAD-final-proposal.pdf#page=8) | Applicants could identify and justify specific location exclusions. The office considered subsidy, speed, latency and delivery timing. Public matching assistance could also enter financing. | A shared project-area unit does not establish identical named locations or lifecycle public cost. This narrative supplies decision rules rather than two complete bid sheets. |
| New York ConnectALL, July 25, 2025 revised RFA, section 7. [Solicitation](https://broadband.ny.gov/system/files/documents/2025/07/connectall-deployment-program-rfa_revised07.25.25.pdf#page=19) | Describes cost and deployment-speed scoring, technical commitments, and proposed awards for competing applications. | The specification lacks two bidders' submitted prices and address rosters establishing matched offers. |
| Minnesota DEED, August 5–8, 2025 direct negotiation round. [Call for location bids](https://mn.gov/deed/assets/bead-direct-negotiation_tcm1045-700662.pdf) · [Official timeline and application forms](https://mn.gov/deed/programs-services/broadband/bead/) | The state invited bids for previously unbid locations and posted a location bid form and budget/pricing workbook. | Blank bid and pricing fields describe requested evidence. They cannot establish two contemporaneous executable offers. |

No case in this set establishes a cheaper executable full-term residential service offer for the same named homes. Additional procurement records from these jurisdictions could change that finding.
