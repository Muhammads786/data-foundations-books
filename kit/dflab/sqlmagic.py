"""The %%sql cell magic: runs one PostgreSQL cell exactly as the book's lab harness does.

The statement runs with autocommit on. If it returns rows, the first 15 are printed as a
plain table, which is what the book shows.
"""

import contextlib

ROWS = 15


def run_sql(code):
    import pandas as pd
    import psycopg2

    with contextlib.closing(psycopg2.connect()) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(code)
            if cur.description:
                cols = [c.name for c in cur.description]
                print(
                    pd.DataFrame(cur.fetchmany(ROWS), columns=cols).to_string(
                        index=False
                    )
                )


def register(ip):
    def sql(line, cell):
        run_sql(cell)

    ip.register_magic_function(sql, magic_kind="cell", magic_name="sql")
