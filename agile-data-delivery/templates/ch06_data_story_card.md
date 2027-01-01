# Data story card and data contract

*Data Foundations Series, Volume 8, Chapter 6, version 0.1. The story is on the front and the contract is on the back. Write both before the build starts.*

## Front: The data story

| Part | Answer |
| --- | --- |
| Question card it comes from | |
| Who decides, and what | |
| The measure, in one sentence | |
| What's left out | |
| Grain: one row stands for | |
| The parts we keep, so totals can be worked out | |
| Ready by, in which time zone | |
| How often it may be late | |

### Acceptance checks

| Check | Expected result, with a number |
| --- | --- |
| The agreed sample gives the agreed answer | |
| No duplicate rows at this grain | |
| One full day matches the source's own total | |
| It still works after the next known change | |
| On a bad day, users see | |
| Only these roles can open it | |

- [ ] The person who asked has read this card.
- [ ] Both sides have worked out the sample by hand and agree.

## Back: The human half of the contract

| Part | Supplier promises | Data team promises |
| --- | --- | --- |
| Contact on the day | | |
| Shape: fields that are always there | | |
| Meaning: a name for each figure, and what it includes | | |
| Timing | | |
| Notice for a change of name or format | | |
| Notice for a change of meaning | | |
| What happens on a bad morning | | |

**Who has the last word on meaning:** ____________________ (data owner)

**What's about to change?** ____________________ **On:** ____________

**Agreed by:** ____________________ (supplier)   ____________________ (user)   ____________________ (data team)

**Date:** ____________   **Review:** ____________ and after any break
