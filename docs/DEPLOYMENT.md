# Deployment Notes

## Development (SQLite)
- Default DB is SQLite: `db.sqlite3`.
- Run migrations and create roles:
  - `python manage.py migrate`
  - `python manage.py seed_roles`

## Production (PostgreSQL)
- Set environment variables and `USE_POSTGRES=1`.
- Required vars: POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_HOST, POSTGRES_PORT.
- Configure ALLOWED_HOSTS, DEBUG=False, and a secret key.

## Printing
- Receipts are HTML templates optimized for 80mm/58mm.
- Print using the browser print dialog with paper size set accordingly.

## Tailwind
- Templates use Tailwind CDN for speed.
- For production, switch to a compiled Tailwind build.
