#!/usr/bin/env bash
# Exit on error
set -o errexit

# Install dependencies
pip install -r requirements.txt

# Run system check
python manage.py check

# Collect static assets
python manage.py collectstatic --no-input

# Apply database migrations
python manage.py migrate

# Seed idempotent database templates, roles & CMS content
python manage.py seed_templates
python manage.py seed_admin_roles
python manage.py seed_cms
