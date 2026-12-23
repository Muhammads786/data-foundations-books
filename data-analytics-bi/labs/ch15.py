"""Run as the restricted S002 reader in a fresh Python kernel."""
from pathlib import Path
from datetime import date
from decimal import Decimal
import psycopg2
from openpyxl import Workbook, load_workbook
from sct_lab import sql, read_pg, spark_session, _connect


def expect_denied(statement):
    try:
        with _connect() as conn, conn.cursor() as cur:
            cur.execute(statement)
    except psycopg2.errors.InsufficientPrivilege:
        return
    raise AssertionError("Unexpected access: " + statement)


def run_lab():
    # Fail before reading data if the connection is privileged or wrong.
    identity = sql("SELECT session_user, current_user").iloc[0]
    assert tuple(identity) == ("df3_store_s002", "df3_store_s002")
    query = """
        SELECT store_id, month_start, orders, goods_cents,
               contract_version
        FROM bi_semantic.store_month_certified
        ORDER BY month_start
    """
    rows = sql(query)
    assert len(rows) > 0 and set(rows.store_id) == {"S002"}
    assert set(rows.contract_version) == {"completed-goods-store-v1"}
    assert not rows.duplicated(["store_id", "month_start"]).any()
    assert sql("""
        SELECT count(*) FROM bi_semantic.store_month_certified
        WHERE store_id <> 'S002'
    """).iat[0, 0] == 0
    for statement in (
        "SELECT * FROM dw.fact_sales LIMIT 1",
        "SELECT * FROM bi_semantic.v_orders_kpi LIMIT 1",
        "UPDATE bi_semantic.store_month_certified SET orders=0 WHERE false",
        "SET ROLE df3_lab",
    ):
        expect_denied(statement)
    spark = spark_session("df3-ch15")
    remote = read_pg(spark, query).collect()
    jdbc = sorted((r.store_id, r.month_start, r.orders,
                   r.goods_cents, r.contract_version) for r in remote)
    local = sorted(tuple(r) for r in rows.itertuples(index=False, name=None))
    assert jdbc == local, "JDBC scope or values differ"
    december = rows[rows.month_start == date(2025, 12, 1)]
    assert len(december) == 1
    o, cents = int(december.orders.iat[0]), int(december.goods_cents.iat[0])
    print(f"S002 December: {o} orders; A$ {Decimal(cents)/100:.2f}")
    print(f"{len(rows)} monthly rows; SQL/JDBC agree; "
          "0 other stores; 4 forbidden statements denied")

    path = Path("SCT-S002-certified-extract.xlsx")
    if path.exists():
        raise FileExistsError(f"Move the previous extract first: {path}")
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Monthly store totals"
    sheet.append(list(rows.columns))
    for row in local:
        sheet.append(row)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    guide = wb.create_sheet("Read me")
    for label, value in [
        ("Dataset", "SCT fictional practice data, 1.1.0 seed 2026 small"),
        ("Scope", "S002 only; physical store channel; monthly grain"),
        ("Metric", "Completed goods less allocated voucher; AUD cents"),
        ("Contract", "completed-goods-store-v1"),
        ("Exported as", "df3_store_s002"),
        ("Use", "Static snapshot; no automatic refresh or access revocation"),
        ("Source", "bi_semantic.store_month_certified"),
        ("AOV", "Divide SUM(goods_cents) by 100 and SUM(orders)"),
    ]:
        guide.append([label, value])
    wb.save(path)
    reopened = load_workbook(path, read_only=True, data_only=True)
    saved = [tuple(r) for r in list(reopened[sheet.title].values)[1:]]
    # Excel date cells reopen as datetimes; compare calendar dates.
    assert [(r[0], r[1].date(), *r[2:]) for r in saved] == local
    reopened.close()
    print("Workbook round-trip PASS:", path.name)


if __name__ == "__main__":
    run_lab()
