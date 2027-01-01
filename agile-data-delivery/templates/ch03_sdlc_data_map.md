# From software delivery to data delivery

*Data Foundations Series, Volume 8, Chapter 3, version 0.1. One page. Fill in the last column with your own team.*

## Part 1: What carries over

| Software habit | Keep it? | How it looks in a data team | In our team |
| --- | --- | --- | --- |
| Small, frequent releases | Yes | One usable table or report at a time | |
| Version control | Yes | Code, calculation rules, and agreed field lists | |
| Automated tests | Yes, and add more | Test the code, then test today's data | |
| Shared goal for the sprint | Yes | Written as something a user can check | |
| Review with real users | Yes | Show real figures, reconciled, not a mock-up | |
| Looking back after each sprint | Yes | Include upstream changes and unplanned work | |

## Part 2: What needs translating

| Software assumption | What breaks | Data translation | In our team |
| --- | --- | --- | --- |
| If we didn't change it, it didn't change | A source changes and our code fails | Check the shape of arriving data before every run | |
| Deployed means done | The job is live, the history is missing | Loaded, reconciled, and used | |
| If it's bad, roll it back | Code returns, wrong or missing records stay | Plan a code repair and a data repair | |
| Similar cards take similar effort | The state of the source is unknown | Look at the source before promising a date | |

## Part 3: Upstream change alert

| Question | Answer |
| --- | --- |
| Which feed? | |
| What do we compare, and with which agreed list? | |
| What happens to data that doesn't match? | |
| Who is told first, and within how many minutes? | |
| Which report owners are told next? | |
| Who decides which planned card moves? | |
| What must be true before the ticket closes? | |

**Agreed by:** ____________________ (data team)   ____________________ (source team)   **Date:** ____________
