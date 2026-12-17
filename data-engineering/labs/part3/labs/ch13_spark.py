"""Spark implementation over the same sealed raw JSON cases as PostgreSQL."""
from pyspark.sql import functions as F
from pyspark.sql.types import StringType
import json


@F.udf(StringType())
def json_kind(raw, key):
    value = json.loads(raw).get(key)
    # Preserve JSON token types: a quoted number is not a JSON number.
    return {int: 'integer', str: 'string'}.get(type(value), 'other')


def evaluate(spark, input_path, versions):
    cases = spark.read.text(str(input_path)).select(
        F.get_json_object('value', '$.case_id').alias('case_id'),
        F.get_json_object('value', '$.feed').alias('feed'),
        F.get_json_object('value', '$.version').cast('int').alias('version'),
        F.get_json_object('value', '$.payload').alias('payload'),
    )
    checks = cases.join(versions.select('feed', 'version').withColumn('supported', F.lit(True)),
                        ['feed', 'version'], 'left')
    def value(key):
        return F.get_json_object('payload', '$.' + key)

    def invalid_text(key):
        return (json_kind('payload', F.lit(key)) != 'string') | (F.trim(value(key)) == '')

    order, web, review = (F.col('feed') == feed for feed in ('orders', 'web_events', 'reviews'))
    reason = (
        F.when(F.col('supported').isNull(), 'UNSUPPORTED_VERSION')
        .when(order & ((json_kind('payload', F.lit('order_id')) != 'integer')
                       | ~value('order_id').rlike('^[1-9][0-9]*$')), 'ORDER_ID_REQUIRED')
        .when(order & ~value('currency').eqNullSafe(F.lit('AUD')), 'CURRENCY_NOT_AUD')
        .when(web & invalid_text('event_id'), 'EVENT_ID_REQUIRED')
        .when(web & invalid_text('event_type'), 'EVENT_TYPE_REQUIRED')
        .when(review & invalid_text('review_id'), 'REVIEW_ID_REQUIRED')
        .when(review & (json_kind('payload', F.lit('rating')) != 'integer'), 'RATING_NOT_INTEGER')
        .when(review & ~value('rating').rlike('^[1-5]$'), 'RATING_OUT_OF_RANGE')
        .otherwise('ACCEPT')
    )
    return checks.select('case_id', 'feed', 'version', reason.alias('reason'))
