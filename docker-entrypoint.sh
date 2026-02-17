#!/bin/bash
# Al-Ghars Al-Tayeb CRM - Docker Entrypoint Script

set -e

echo "🚀 Starting Al-Ghars Al-Tayeb CRM..."

# Run migrations
echo "📦 Running database migrations..."
python manage.py migrate --noinput

# Create default roles if needed
echo "👥 Setting up user roles..."
python manage.py seed_roles 2>/dev/null || echo "ℹ️  Roles setup skipped"

# Collect static files
if [ "$DEBUG" = "False" ] || [ "$DEBUG" = "false" ]; then
    echo "📁 Collecting static files..."
    python manage.py collectstatic --noinput --clear
fi

echo "✅ Setup complete! Starting application..."

# Execute the main command
exec "$@"
