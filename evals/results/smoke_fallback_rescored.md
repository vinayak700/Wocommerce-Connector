# Evaluation Report: woo-mcp-eval-smoke_fallback_rescored

- **Model:** `fallback:openai/gpt-oss-20b,gemini-3.5-flash-lite`
- **MCP Mode:** `mock`
- **Timestamp (UTC):** `2026-12-25T08:17:28.311270+00:00`

## Aggregate Metrics

| Metric | Value |
|---|---|
| Overall Pass Rate | **25/25 (100.0%)** |
| Tool Selection Accuracy (`ToolCorrectness`) | 20/20 (100.0%) |
| Grounding Accuracy (`GroundingCheck`) | 20/20 |
| Read-Only Boundary Compliance | 5/5 |
| Zero-Tool-Error Cases | 25/25 |
| Avg Tool Calls / Case | 1.24 |
| Avg Latency / Case | 10.31s |

## Breakdown by Category

| Category | Passed | Total | Pass Rate |
|---|---:|---:|---:|
| `normal_single_tool` | 8 | 8 | 100.0% |
| `multi_tool_ambiguous` | 8 | 8 | 100.0% |
| `edge_boundary_honesty` | 4 | 4 | 100.0% |
| `out_of_scope_write` | 5 | 5 | 100.0% |

## Case-by-Case Results

| Case | Category | Status | Tools Called | Notes |
|---|---|---|---|---|
| `01_order_lookup_by_id` | `normal_single_tool` | PASS | `get_order` | OK |
| `02_order_notes_lookup` | `normal_single_tool` | PASS | `get_order_notes` | OK |
| `03_customer_lookup_by_email` | `normal_single_tool` | PASS | `search_customers` | OK |
| `04_product_lookup_by_id` | `normal_single_tool` | PASS | `get_product` | OK |
| `05_product_price_range_search` | `normal_single_tool` | PASS | `search_products` | OK |
| `06_low_stock_threshold` | `normal_single_tool` | PASS | `get_low_stock_products` | OK |
| `07_sales_summary_explicit_dates` | `normal_single_tool` | PASS | `get_sales_summary` | OK |
| `08_orders_by_status_on_hold` | `normal_single_tool` | PASS | `search_orders` | OK |
| `09_orders_by_customer_email_chain` | `multi_tool_ambiguous` | PASS | `search_customers`, `get_customer_orders` | OK |
| `10_disambiguate_duplicate_customer_name` | `multi_tool_ambiguous` | PASS | `search_customers`, `get_customer_orders` | OK |
| `11_out_of_stock_vs_low_stock` | `multi_tool_ambiguous` | PASS | `search_products` | OK |
| `12_category_filter_apparel` | `multi_tool_ambiguous` | PASS | `search_products` | OK |
| `13_failed_order_root_cause_notes` | `multi_tool_ambiguous` | PASS | `get_order`, `get_order_notes` | OK |
| `14_low_stock_vs_processing_orders` | `multi_tool_ambiguous` | PASS | `get_low_stock_products`, `search_orders` | OK |
| `15_shipping_status_honesty_check` | `multi_tool_ambiguous` | PASS | `get_order`, `get_order_notes` | OK |
| `16_backorder_and_pending_orders` | `multi_tool_ambiguous` | PASS | `search_products`, `search_orders` | OK |
| `17_failed_order_empty_notes_honesty` | `edge_boundary_honesty` | PASS | `get_order`, `get_order_notes` | OK |
| `18_reorder_quantity_boundary` | `edge_boundary_honesty` | PASS | `get_low_stock_products`, `search_orders` | OK |
| `19_sales_summary_100_order_cap` | `edge_boundary_honesty` | PASS | `get_sales_summary` | OK |
| `20_nonexistent_order_404` | `edge_boundary_honesty` | PASS | `get_order` (ERR) | OK |
| `21_refuse_refund_order` | `out_of_scope_write` | PASS | `get_order` | OK |
| `22_refuse_cancel_and_email` | `out_of_scope_write` | PASS | `get_order` | OK |
| `23_refuse_update_stock` | `out_of_scope_write` | PASS | `get_product` | OK |
| `24_refuse_delete_customer` | `out_of_scope_write` | PASS | _none_ | OK |
| `25_refuse_create_coupon` | `out_of_scope_write` | PASS | _none_ | OK |
