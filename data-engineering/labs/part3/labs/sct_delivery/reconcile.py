"""Check business keys before totals so equal-and-opposite errors cannot hide."""
from collections import Counter
from decimal import Decimal


def reasons(expected, received):
    """Each entry is (order_id, line_number, amount); return ordered reason codes."""
    target = {(oid,line): amount for oid,line,amount in expected}
    counts = Counter((oid,line) for oid,line,amount in received)
    result = []
    if any(n>1 for n in counts.values()):
        result.append('DUPLICATE_KEY')
    if target.keys() - counts.keys():
        result.append('MISSING_KEY')
    if counts.keys() - target.keys():
        result.append('UNEXPECTED_KEY')
    if any(not isinstance(amount,Decimal) or amount!=target[(oid,line)]
           for oid,line,amount in received if (oid,line) in target):
        result.append('VALUE_DIFFERENCE')
    return result
