# Source System Change Log — Southern Cross Traders

*Fictional. This is the kind of note an operations or IT team writes, and the kind analysts often never see.*
*Several chapters ask you to find these changes in the data first, then read this file to confirm.*

| Date | System | Change | Impact on data |
|---|---|---|---|
| 2024-08-15 | Stores | New store opened (last store in `stores`, see `opened_date`) | No orders for that store before this date. Same-store comparisons must exclude it. |
| 2025-01-01 | Pricing | Price increase of ~6% on about one-third of products | `order_items.unit_price` differs from `products.unit_price` for those products from 2025. The product master keeps only the *current list price*. |
| 2025-04-01 | Mobile app 5.0 | Tracking SDK upgraded to event `schema_version` 2 | `properties.product_id` renamed to `properties.item_id`; new `consent` object. Old web events keep version 1. |
| 2025-06-30 | Stores | One store closed (see `closed_date`) | No orders for that store after this date. |
| 2025-07-01 | Order system | `orders.total_amount` now **includes** `delivery_fee` | Before this date `total_amount` = subtotal − discount. From this date = subtotal − discount + delivery fee. Revenue trends across this date are not comparable without adjusting. |
| ongoing | POS terminals | Store terminals sync to head office when the network is available | Some store orders arrive days late (`created_at` much later than `order_ts`). |
| ongoing | Order integration | Integration retries can re-send an order | The same `order_id` can appear twice in `raw.orders`. |
| ongoing | Carriers | One carrier sends delivered time in local time instead of UTC | A few `delivered_ts` values are earlier than `dispatched_ts`. |
| ongoing | Freezer sensors | Gateway buffers readings when offline; firmware update on one device switched units | Late `received_ts`; one device reports Fahrenheit (`temp_unit = 'F'`). |

## Time conventions (read this before any time-based analysis)

| Column | Time zone |
|---|---|
| `orders.order_ts` | **Store local time** for store orders; **UTC** for online orders (`store_id = 'S000'`) |
| `orders.created_at`, `orders.updated_at` | UTC |
| `payments.payment_ts` | Same clock as `order_ts` of the order |
| `deliveries.dispatched_ts`, `delivered_ts` | UTC (with the carrier exception above) |
| `web_events.event_ts` | UTC (ISO 8601 with `Z`) |
| `sensor_readings.reading_ts`, `received_ts` | UTC (ISO 8601 with `Z`) |
| `customers.signup_ts`, `customer_changes.changed_at` | Local time of the channel used |
| `regions.timezone` | IANA time zone name for each state's stores |
