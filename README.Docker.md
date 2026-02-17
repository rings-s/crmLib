# 🐳 Docker Deployment Guide - Al-Ghars Al-Tayeb CRM

Complete Docker setup for Django 6 CRM with SQLite production deployment.

## 📋 Prerequisites

- Docker Engine 20.10+
- Docker Compose 2.0+
- 2GB RAM minimum
- 10GB disk space

## 🚀 Quick Start

### Production Deployment

```bash
# 1. Copy environment file
cp .env.production .env

# 2. Edit .env and set your SECRET_KEY
nano .env

# 3. Build and start
docker-compose up -d

# 4. Create superuser
docker-compose exec web python manage.py createsuperuser

# 5. Access the app
# Open browser: http://localhost:8000
```

### Development Mode

```bash
# Start with hot reload
docker-compose -f docker-compose.dev.yml up

# The app will auto-reload on code changes
```

## 📁 Directory Structure

```
crm/
├── Dockerfile                 # Production container definition
├── docker-compose.yml         # Production orchestration
├── docker-compose.dev.yml     # Development environment
├── docker-entrypoint.sh       # Startup script
├── requirements.txt           # Python dependencies
├── .dockerignore             # Files excluded from build
├── .env.production           # Environment template
└── data/                     # SQLite database (auto-created)
    └── db.sqlite3           # Persistent database file
```

## 🔧 Configuration

### Environment Variables (.env)

```bash
# Required
DJANGO_SECRET_KEY=your-secret-key-here
ALLOWED_HOSTS=localhost,127.0.0.1,yourdomain.com

# Optional
DEBUG=False
LANGUAGE_CODE=ar
TIME_ZONE=Asia/Riyadh
```

### Generate Secret Key

```bash
python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

## 📦 Common Commands

### Container Management

```bash
# Start services
docker-compose up -d

# Stop services
docker-compose down

# View logs
docker-compose logs -f

# Restart services
docker-compose restart

# Rebuild after code changes
docker-compose up -d --build
```

### Django Management

```bash
# Run migrations
docker-compose exec web python manage.py migrate

# Create superuser
docker-compose exec web python manage.py createsuperuser

# Collect static files
docker-compose exec web python manage.py collectstatic

# Django shell
docker-compose exec web python manage.py shell

# Seed user roles
docker-compose exec web python manage.py seed_roles
```

### Database Management

```bash
# Backup database
docker-compose exec web sqlite3 /app/data/db.sqlite3 ".backup '/app/data/backup.db'"

# Or copy from host
cp data/db.sqlite3 data/backup-$(date +%Y%m%d).db

# Restore database
docker-compose down
cp data/backup.db data/db.sqlite3
docker-compose up -d
```

## 🔒 Production Checklist

- [ ] Set strong `DJANGO_SECRET_KEY` in `.env`
- [ ] Set `DEBUG=False` in `.env`
- [ ] Configure `ALLOWED_HOSTS` with your domain
- [ ] Create regular database backups
- [ ] Set up volume backups for `/app/data`
- [ ] Use reverse proxy (nginx/traefik) for HTTPS
- [ ] Configure firewall rules
- [ ] Set up monitoring and logging

## 🌐 Nginx Reverse Proxy (Optional)

```nginx
server {
    listen 80;
    server_name yourdomain.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static/ {
        alias /path/to/crm/staticfiles/;
    }
}
```

## 🐛 Troubleshooting

### Port Already in Use

```bash
# Check what's using port 8000
sudo lsof -i :8000

# Change port in docker-compose.yml
ports:
  - "8001:8000"  # Use 8001 instead
```

### Permission Issues

```bash
# Fix ownership
sudo chown -R 1000:1000 data/

# Or run as root (not recommended)
docker-compose exec -u root web bash
```

### Database Locked

```bash
# Stop all containers
docker-compose down

# Start fresh
docker-compose up -d
```

### View Container Logs

```bash
# All logs
docker-compose logs

# Follow logs
docker-compose logs -f web

# Last 100 lines
docker-compose logs --tail=100 web
```

## 📊 Performance Optimization

### Adjust Gunicorn Workers

Edit `Dockerfile` CMD line:

```dockerfile
CMD ["gunicorn", "crm.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \  # Increase workers
     "--timeout", "120"]  # Increase timeout
```

### Enable WhiteNoise for Static Files

Already configured! WhiteNoise serves static files efficiently without nginx.

## 🔄 Updates & Maintenance

### Update Application

```bash
# Pull latest code
git pull

# Rebuild containers
docker-compose up -d --build

# Run migrations
docker-compose exec web python manage.py migrate
```

### Container Health Check

```bash
# Check container status
docker-compose ps

# Check health
docker inspect crm-web | grep -A 10 Health
```

## 📱 Accessing the App

- **Main App**: http://localhost:8000
- **Admin Panel**: http://localhost:8000/admin
- **POS System**: http://localhost:8000/ (after login)

## 🆘 Support

For issues or questions:
1. Check logs: `docker-compose logs -f`
2. Verify .env configuration
3. Ensure data/ directory has correct permissions
4. Review Docker and Django documentation

## 📄 License

Al-Ghars Al-Tayeb CRM - Arabic Retail Management System
