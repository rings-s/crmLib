# 🚀 Quick Start - Al-Ghars Al-Tayeb CRM

## ⚡ Docker Production Deployment (Recommended)

### 1. First Time Setup

```bash
# Copy environment template
cp .env.production .env

# Generate a secure secret key
python3 -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# Edit .env and paste the secret key
nano .env
```

### 2. Build and Start

```bash
# Build the Docker image
docker-compose build

# Start the application
docker-compose up -d

# Check if it's running
docker-compose ps
```

### 3. Initialize Database

```bash
# Create superuser account
docker-compose exec web python manage.py createsuperuser

# Access the application
# Browser: http://localhost:8000
```

### 4. Stop the Application

```bash
docker-compose down
```

---

## 💻 Local Development (Without Docker)

### 1. Setup Virtual Environment

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate  # Linux/Mac
# OR
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Database Setup

```bash
# Run migrations
python manage.py migrate

# Create roles
python manage.py seed_roles

# Create superuser
python manage.py createsuperuser
```

### 3. Run Development Server

```bash
python manage.py runserver

# Access: http://localhost:8000
```

---

## 📦 Available Commands

### Docker Commands

```bash
# View logs
docker-compose logs -f

# Run Django commands
docker-compose exec web python manage.py <command>

# Backup database
cp data/db.sqlite3 backup-$(date +%Y%m%d).db

# Restart services
docker-compose restart

# Rebuild after code changes
docker-compose up -d --build
```

### Django Commands

```bash
# Create migrations
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Collect static files
python manage.py collectstatic

# Django shell
python manage.py shell
```

---

## 🔧 Configuration

### Environment Variables (.env)

```env
DEBUG=False
DJANGO_SECRET_KEY=your-generated-secret-key-here
ALLOWED_HOSTS=localhost,127.0.0.1,yourdomain.com
LANGUAGE_CODE=ar
TIME_ZONE=Asia/Riyadh
```

### Update Code

```bash
# Pull latest changes
git pull

# With Docker
docker-compose up -d --build
docker-compose exec web python manage.py migrate

# Without Docker
pip install -r requirements.txt
python manage.py migrate
```

---

## 📱 Access Points

- **POS System**: http://localhost:8000/
- **Admin Panel**: http://localhost:8000/admin/
- **Login**: http://localhost:8000/accounts/login/

---

## 🆘 Common Issues

### Port 8000 Already in Use

```bash
# Find what's using the port
sudo lsof -i :8000

# Kill the process
kill -9 <PID>

# Or change port in docker-compose.yml
ports:
  - "8001:8000"
```

### Database Locked Error

```bash
# Stop all containers
docker-compose down

# Start fresh
docker-compose up -d
```

### Permission Denied on docker-entrypoint.sh

```bash
chmod +x docker-entrypoint.sh
docker-compose up -d --build
```

---

## 📚 More Documentation

- **Full Docker Guide**: See `README.Docker.md`
- **Project Documentation**: See `CLAUDE.md`
- **Advanced Features**: See `ADVANCED_FEATURES_SUMMARY.md`
