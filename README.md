# TeamFlow — ELEC3609/9609 Group09

## Project Overview

TeamFlow is a full-stack football team management application developed for ELEC3609/9609 at the University of Sydney.

Planned features include team discovery, user accounts, supporter favourites, manager workflows, player rosters, announcements, and administrative functions.

The current version is the project foundation. Business functionality will be introduced through separate feature branches.

## Technology Stack

- Backend: Python 3.11, Django 5.2.6, Django REST Framework
- Frontend: React 19, Vite 7, JavaScript, CSS
- Database: SQLite for local development
- Version Control: Git and USYD GitHub

Python dependency versions are listed in `requirements.txt`.

Frontend dependencies are specified in `frontend/package.json` and locked in `frontend/package-lock.json`.

## Project Structure

- `backend/`: Django backend application
- `backend/teamflow_config/`: Django settings and routing
- `frontend/`: React and Vite application
- `frontend/src/`: Frontend source code
- `docs/`: Project documentation
- `scripts/`: Development scripts
- `requirements.txt`: Python dependencies
- `.gitignore`: Ignored local and generated files

## Prerequisites

Install Python 3.11, Node.js 24, npm 11, and Git.

The following commands assume Windows PowerShell and the repository root directory.

## Backend Installation

1. Create a virtual environment:

   `py -3.11 -m venv backend\.venv`

2. Install dependencies:

   `.\backend\.venv\Scripts\python.exe -m pip install -r requirements.txt`

3. Apply Django database migrations:

   `.\backend\.venv\Scripts\python.exe backend\manage.py migrate`

## Frontend Installation

Install dependencies with:

`npm.cmd --prefix frontend ci`

## Environment Configuration

Django uses two environment variables:

- `DJANGO_DEBUG`: defaults to `true` for local development.
- `DJANGO_SECRET_KEY`: required when `DJANGO_DEBUG=false`.

For local development:

`$env:DJANGO_DEBUG = "true"`

The default development secret key must never be used for production.

Do not commit real secrets, authentication tokens, or `.env` files.

## Running the Application

Run the backend in one PowerShell terminal:

`.\backend\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000`

Run the frontend in a second PowerShell terminal:

`npm.cmd --prefix frontend run dev`

Open http://127.0.0.1:5173/ to access the React frontend.

Django's health endpoint is http://127.0.0.1:8000/api/health/.

Vite proxies requests beginning with `/api` to Django on port 8000.

## Testing

Django system check:

`.\backend\.venv\Scripts\python.exe backend\manage.py check`

Django foundation tests:

`.\backend\.venv\Scripts\python.exe backend\manage.py test teamflow_config.tests`

Frontend production build:

`npm.cmd --prefix frontend run build`

## Git Workflow

Each feature is developed on a separate Git branch.

1. Synchronise the local `main` branch.
2. Create a descriptive feature branch.
3. Implement and test the relevant functionality.
4. Create meaningful Git commits.
5. Push the feature branch to the Group09 repository.
6. Open a Pull Request targeting `main`.
7. Request review from another team member.
8. Merge after review and approval.

Examples of planned branches:

- `chore/bootstrap`
- `feat/database-models`
- `feat/authentication`
- `feat/public-teams`
- `feat/manager-roster`
- `feat/admin-panel`

All contributors must use their own USYD GitHub accounts.

## Current Implementation Status

Completed:

- Django project initialisation
- React and Vite project initialisation
- Django health-check API
- Initial Django unit test
- Frontend production build
- Local backend and frontend HTTP integration checks

Planned:

- Database models
- Authentication and authorisation
- Public team discovery
- Supporter features
- Manager features
- Custom administrator interface
- External API integration
- Comprehensive backend testing

## Notes

This project currently targets local development.

Production deployment is not required for the assignment.

Do not commit virtual environments, `node_modules`, build outputs, local SQLite databases, or secrets.

The current foundation is not the final application.