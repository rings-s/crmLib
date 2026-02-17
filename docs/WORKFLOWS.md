# Core Workflows

## Product & Inventory
1. Create product with barcode, base unit, pricing.
2. Define unit conversions in ProductUnit.
3. Stock is stored as base units in StockItem.

Low stock check:
- When adding to cart, available base units are compared.
- If insufficient, show: "الصنف غير متوفر – يجب إعادة الطلب".
- Final sale still validates inside the transaction.

## Purchases (Suppliers)
1. Create PurchaseInvoice with lines.
2. Each line is converted to base units.
3. Inventory increases via StockMove and StockItem.
4. If payment is credit, Supplier.balance increases.

## Sales & POS
1. POS adds items by barcode into a session cart.
2. Checkout creates a SaleInvoice and SaleLines.
3. Stock decreases transactionally.
4. If credit, Customer.balance increases.
5. Receipt is rendered for 80mm/58mm printers.

## Returns (Optional)
- Use MovementType.RETURN_IN or RETURN_OUT.
- Reverse inventory adjustments and link to reference.
