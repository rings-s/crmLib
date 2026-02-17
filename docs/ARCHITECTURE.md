# Architecture Overview

Store: الغرس الطيب

## Goals
- Accurate, transactional inventory and accounting.
- POS speed with HTMX over Django templates.
- Arabic (RTL) + English (LTR) support.
- Clean Django app boundaries for maintainability.

## High-Level Components
- apps.catalog: products, barcodes, unit conversions.
- apps.inventory: stock balances and immutable stock movements.
- apps.purchases: supplier invoices and stock inflow.
- apps.sales: POS, sales invoices, receipts, stock outflow.
- apps.partners: suppliers/customers and credit balances.
- apps.reporting: monthly/yearly aggregations.
- apps.core: shared enums, permissions, role seed command.

## Data Integrity
- All purchase/sale creation runs inside transactions.
- Stock is stored in base units and moved using a conversion table.
- Negative stock is blocked at write-time; HTMX POS warns on add.

## Roles
- Owner: full access.
- Cashier: POS + sales only.
- Stock Manager: product and inventory management.
- Accountant: reports only.

Role groups are created via `python manage.py seed_roles`.
