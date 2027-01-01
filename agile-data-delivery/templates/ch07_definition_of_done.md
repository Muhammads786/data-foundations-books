# Definition of Done and AI review checklist

*Data Foundations Series, Volume 8, Chapter 7, version 0.2. Use it for every release. A tick needs evidence beside it.*

**Release:** ____________________   **Date:** ____________   **Released by:** ____________________

## Part 1: Definition of Done

| # | Done means | Evidence (link, name, or result) | Met? |
| ---: | --- | --- | --- |
| 1 | The code is in version control, and a second person has read it. | | |
| 2 | It ran in a test environment first, on masked or made-up data. | | |
| 3 | Totals match the source, or the difference is explained. | | |
| 4 | Personal fields are masked, and access is limited to named roles. **No exceptions.** | | |
| 5 | Meaning, owner, and retention period are written down. | | |
| 6 | We can undo the code and repair the data. We've tried it. | | |
| 7 | Anything an AI assistant wrote was checked by a person who can explain it. | | |
| 8 | Users know what's ready, what isn't, and who to call. | | |
| 9 | A named person is booked to watch the first scheduled run. | | |

Named roles with an approved need may see real values through a separate, restricted view. Agree them beforehand and list them here: ____________________

**After release.** This can't be ticked before the release goes out.

- [ ] The person booked on line 9 watched the first scheduled run. Name, time, and result: ____________________

## Part 2: If a line isn't met

| Line | What's missing | Finished by | Accepted by (data owner) |
| --- | --- | --- | --- |
| | | | |
| | | | |

These delays are our own choice. The Scrum Guide doesn't allow for them.

Line 4 can't go in this table. If it isn't met, release something smaller. A stop on personal details is lifted when the masking check passes and the data owner confirms it, and not before.

**What could go out safely today?** ____________________

## Part 3: Two rollbacks

| | Code | Data |
| --- | --- | --- |
| What we go back to | | |
| Who can do it, including at 7 am | | |
| Which records would be wrong | Not needed | |
| How we rebuild them | Not needed | |
| What users see in the meantime | | |
| Is the old side still loaded with new records, and until what date? | Not needed | |
| Last time we tried it | | |

## Part 4: AI-assisted work

Fill this in when an assistant wrote any of the SQL, code, tests, or documentation.

- [ ] The person submitting it can explain every line.
- [ ] The result matches a control total worked out another way: ____________________
- [ ] One row after each join stands for what we think it does.
- [ ] Dates use the right time zone.
- [ ] Missing, cancelled, and duplicate records are handled on purpose.
- [ ] Every table, column, and function in it exists.
- [ ] A person wrote, or worked out by hand, at least one of the expected results.
- [ ] No customer records, passwords, or keys were pasted into a tool that isn't approved.

**What the assistant got wrong, if anything:** ____________________

**Reviewed by:** ____________________   **Date:** ____________
