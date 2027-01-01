# Wave plan and reconciliation gate

*Data Foundations Series, Volume 8, Chapter 11, version 0.2. Part 1 is for the whole move. Copy Parts 2 to 4 for each wave.*

**What we're moving:** ____________________   **From:** ____________   **To:** ____________

## Part 1: The waves

| Wave | What moves | Why now | Who uses it | What we'll delete and not move |
| --- | --- | --- | --- | --- |
| 0. Trial | | To find out what we don't know | | |
| 1 | | | | |
| 2 | | | | |
| Reports and extracts | | After the data under them is proved | | |

- [ ] Wave 0 includes something awkward, such as the end of a financial year.
- [ ] The data owner has agreed what will be deleted.

## Part 2: The parallel run

| | Answer |
| --- | --- |
| Which side is official | |
| How new data reaches both sides, before and after the switch | |
| What we compare, and how often | |
| How many days in a row without an unexplained difference | |
| Which awkward days it has to cover | |
| Date of the decision to switch | |
| Date when we give up the way back | |

## Part 3: The gate for wave ____

| # | Check | Result | Evidence | Clear? |
| ---: | --- | --- | --- | --- |
| 1 | Row counts match by store and month | | | |
| 2 | Totals match by store and month, in the business time zone | | | |
| 3 | Rows match one by one on their key | | | |
| 4 | Three reports that people use give the same figures on both sides | | | |
| 5 | Masking, access, and retention work on the new side | | | |

A check that hasn't been run isn't clear.

| Difference found | Explanation | Accepted by | Date |
| --- | --- | --- | --- |
| | | | |
| | | | |

## Part 4: The decision

| Role | Name |
| --- | --- |
| Runs the checks. Not the person who wrote the copy job. | |
| Says yes | |
| Can say go back, alone, on the first morning | |

**How we go back, step by step:** ____________________

**How long it takes. We've tried it on:** ____________________

- [ ] The next wave doesn't load until this one is clear.
- [ ] Users know what changed, what didn't, and who to call.

**After the switch, until we give up the way back:**

- [ ] New data still loads into both sides, and we still compare them.
- [ ] People can't change the old side. The load job still can.
- [ ] Corrections go through the job, so that both sides get them.

**On the date when we give up the way back, and not before:**

- [ ] The person who says yes has confirmed it. Name and date: ____________________
- [ ] The old side's load is stopped, and the old side is fully read-only.
- [ ] There's a date for its retirement: ____________
