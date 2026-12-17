"""Draft Chapter 6 contract oracle. Arrival labels are a test fixture, not source CDC."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

UTC = timezone.utc

@dataclass(frozen=True)
class Arrival:
    receipt_id: str
    order_id: int
    created: datetime
    release_sequence: int


def dt(day, hour):
    return datetime(2025,11,day,hour,tzinfo=UTC)


FIXTURE=(
    Arrival('r1',56,dt(3,9),1),
    Arrival('r2',84,dt(4,9),2),
    Arrival('r3',84,dt(4,9),3),   # Same created timestamp AND order ID; separate receipt.
    Arrival('r4',1147,dt(4,9),4), # A tied timestamp newly visible after the first publish.
    Arrival('r5',1442,dt(4,6),5), # Late inside the one-day overlap.
    Arrival('r6',1449,dt(2,6),6), # Late outside even an overlapped cursor.
    Arrival('r7',1707,dt(5,8),7),
)


def select_attempt(snapshot, last_success, upper_created, release_boundary, overlap):
    """Return ordered evidence keys, never a changed cursor or business dedup decision."""
    lower = last_success - overlap
    return tuple(r.receipt_id for r in sorted(snapshot,key=lambda r:(r.created,r.receipt_id))
                 if r.release_sequence <= release_boundary and lower <= r.created <= upper_created)


def main():
    # After r1–r3 appeared and published, the cutoff was 4 November at 09:00 UTC.
    last_success, upper = dt(4,9), dt(5,8)
    naive = tuple(r.receipt_id for r in FIXTURE if last_success < r.created <= upper)
    repeated = select_attempt(FIXTURE,last_success,upper,7,timedelta(days=1))
    assert naive == ('r7',)
    assert repeated == ('r1','r5','r2','r3','r4','r7')
    assert 'r4' in repeated and 'r5' in repeated and 'r6' not in repeated
    committed_receipts={'r1','r2','r3'}
    repaired=committed_receipts|set(repeated)
    full_audit={r.receipt_id for r in FIXTURE if r.release_sequence<=7 and r.created<=upper}
    assert sorted(full_audit-repaired)==['r6']
    # This script is only the arithmetic oracle. The planned SQL and Spark lab must commit
    # the publication and cursor atomically; a held publish cannot move the cursor.
    print('naive:',naive,'bounded candidate:',repeated,'out-of-window audit:',sorted(full_audit-repaired))

if __name__=='__main__':
    main()
