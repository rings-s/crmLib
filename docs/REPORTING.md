# Reporting Logic

## Monthly Reports
- Sales total: sum of SaleInvoice.total in month.
- Purchases total: sum of PurchaseInvoice.total in month.
- Profit: sales total - sum(SaleLine.unit_cost * quantity).
- Discounts: sum of SaleInvoice.discount in month.
- Outstanding credit: sum of Supplier.balance + Customer.balance.
- Top products: highest quantity from SaleLine.
- Supplier summary: total purchases by supplier.

## Yearly Reports
- Yearly sales and purchases totals.
- Yearly profit based on stored sale line cost.
- Product performance: quantity and revenue by product.
- Supplier performance: purchases by supplier.
- Monthly comparison: aggregated totals for months 1-12.

The calculations live in `apps/reporting/services.py` and can be used by
Django views or exported to CSV.
