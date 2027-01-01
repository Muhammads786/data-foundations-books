# Release gate plan

*Data Foundations Series, Volume 8, Chapter 12, version 0.2. Write Parts 1 and 2 the week before the sprint, and send the rules then. Part 3 is for release day.*

**Release:** ____________________   **Planned for:** ____________

## Part 1: Every check has a day and a name

| # | Definition of Done line | Check or sign-off | Working day | Who runs it | Who decides |
| ---: | --- | --- | --- | --- | --- |
| 1 | Code in version control and read by someone else | Check | Every change | | |
| 2 | Ran in a test environment, on masked or made-up data | Check | | | |
| 3 | Totals match the source | Both | | | |
| 4 | Personal fields masked, access limited. **No exceptions.** | Both | Rules sent the week before, agreed by day 3. Check before the first load, then every run | | |
| 5 | Meaning, owner, and retention written down | Sign-off | Sent the week before, agreed by day 3 | | |
| 6 | Code and data can be undone, and we've tried it | Check | | | |
| 7 | AI-written work checked by a person who can explain it | Check | Every change | | |
| 8 | Users know what's ready and who to call | Check | | | |
| 9 | A named person is booked to watch the first scheduled run | Check | By day 7 | | |

**After release:** the person booked on line 9 watched the first scheduled run. Name, time, and result: ____________________

## Part 2: Two small approvals

| | 1. The rules | 2. The evidence |
| --- | --- | --- |
| Sent to | | |
| Sent on | The week before the sprint: ____________ | |
| Deputy | | |
| Weeks when they can't answer | | |
| Needed by | Day 3: ____________ | |
| Decisions, numbered | | Do the results meet the rules we agreed? |
| Answer and date | | |

Allow at least a week for the rules. If nobody answers, the release date moves. Silence isn't a yes.

## Part 3: Go or stop

| Line | Passed, failed, or not run | Exception signed? | Clear? |
| --- | --- | --- | --- |
| | | | |
| | | | |

- [ ] Not run counts as stop.
- [ ] The person who built it isn't the person who approved it.
- [ ] No stop on personal details is open. A stop is lifted when the check passes and the data owner confirms it, and not before.
- [ ] Every card for this release is closed on the board, or its open work is written below.

**Release time, chosen by the Product Owner:** ____________________

**Decision:** GO / STOP   **By:** ____________________   **Time:** ____________

## Part 4: Exceptions

Line 4 can't go in this table. Release something smaller.

| Line | What's missing | What could happen | Accepted by | What users are told | Ends on |
| --- | --- | --- | --- | --- | --- |
| | | | | | |
| | | | | | |

**The same line has needed an exception in ____ of the last ____ releases.** If that's most of them, move the check or change it.
