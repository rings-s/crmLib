# Al-Ghars Al-Tayeb CRM - Makefile
# Quick commands for Docker and Django management

.PHONY: help build up down restart logs shell migrate superuser backup

help: ## Show this help message
	@echo "🛠️  Al-Ghars Al-Tayeb CRM - Available Commands"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# Docker Commands
build: ## Build Docker images
	docker-compose build

up: ## Start services in background
	docker-compose up -d

down: ## Stop all services
	docker-compose down

restart: ## Restart all services
	docker-compose restart

logs: ## View application logs
	docker-compose logs -f web

ps: ## Show running containers
	docker-compose ps

# Django Commands
shell: ## Open Django shell
	docker-compose exec web python manage.py shell

migrate: ## Run database migrations
	docker-compose exec web python manage.py migrate

makemigrations: ## Create new migrations
	docker-compose exec web python manage.py makemigrations

superuser: ## Create superuser account
	docker-compose exec web python manage.py createsuperuser

collectstatic: ## Collect static files
	docker-compose exec web python manage.py collectstatic --noinput

seed-roles: ## Seed user roles
	docker-compose exec web python manage.py seed_roles

# Maintenance Commands
backup: ## Backup SQLite database
	@mkdir -p backups
	@cp data/db.sqlite3 backups/backup-$$(date +%Y%m%d-%H%M%S).db
	@echo "✅ Database backed up to backups/"

clean: ## Remove containers and volumes
	docker-compose down -v
	rm -rf data/*.db

rebuild: ## Rebuild and restart services
	docker-compose up -d --build

# Development Commands
dev: ## Start in development mode
	docker-compose -f docker-compose.dev.yml up

dev-down: ## Stop development mode
	docker-compose -f docker-compose.dev.yml down

# Testing Commands
test: ## Run tests
	docker-compose exec web python manage.py test

coverage: ## Run tests with coverage
	docker-compose exec web coverage run --source='.' manage.py test
	docker-compose exec web coverage report

# Production Commands
deploy: build up migrate seed-roles collectstatic ## Full deployment (build, up, migrate, seed roles, collect static)

status: ## Check application status
	@echo "📊 Container Status:"
	@docker-compose ps
	@echo ""
	@echo "💾 Database Size:"
	@du -sh data/db.sqlite3 2>/dev/null || echo "Database not found"
	@echo ""
	@echo "📁 Disk Usage:"
	@docker-compose exec web df -h /app 2>/dev/null || echo "Container not running"
