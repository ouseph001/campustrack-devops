# CampusTrack - Student Study Tracker

CampusTrack is a full-stack web application that helps a college student stay on top of studies. It tracks assignments, attendance (with the 75% rule calculated automatically) and upcoming exams. It is built as a DevOps project: the source is on GitHub, the frontend and backend run in Docker containers, a GitHub Actions pipeline builds and deploys them, and the application runs on an AWS EC2 instance.

## Key features

- Login checked by the backend (token-based, every data request needs the token)
- **Assignments:** add, mark done and delete, with overdue warnings
- **Attendance:** mark present or absent per subject; the app shows the percentage and tells you how many classes you can still miss, or how many you must attend to reach 75%
- **Exams:** add tests with a live "days left" countdown
- **Dashboard:** pending work, overall attendance, next exam and what needs attention
- Server status shown on the login page (`/api/health`)

## Technologies used

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript (single-page app), served by Nginx |
| Backend | Python 3.12 REST API using only the standard library |
| Containers | Docker, Docker Compose |
| CI/CD | GitHub Actions, Docker Hub |
| OS | Ubuntu 24.04 Linux (EC2 host), Alpine Linux (containers) |
| Cloud | AWS VPC, public subnet, internet gateway, route table, security group, EC2 |

Data is held in memory, so there is no database or database credentials. It resets when the backend container restarts.

## Project structure

```
campustrack/
├── frontend/
│   ├── Dockerfile               <- frontend image (Nginx)
│   ├── nginx.conf.template      <- serves the app, forwards /api to the backend
│   └── public/                  <- index.html, css/styles.css, js/app.js
├── backend/
│   ├── Dockerfile               <- backend image (Python)
│   ├── src/app.py               <- routes and logic
│   ├── src/server.py            <- entry point
│   └── tests/test_api.py        <- automated API tests
├── .github/workflows/ci-cd.yml  <- CI/CD workflow
├── deploy/ec2-setup.sh          <- one-time EC2 server setup
├── docker-compose.yml
├── .env.example
├── DEPLOYMENT.md                <- complete AWS and GitHub setup guide
└── README.md
```

## How the frontend talks to the backend

The browser calls relative URLs such as `/api/assignments`. Nginx in the frontend container forwards `/api/` to the backend container over the Docker network, so the backend port is never exposed to the internet.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Health check (public) |
| POST | `/api/auth/login` | Log in, returns a token (public) |
| GET | `/api/summary` | Dashboard numbers |
| GET / POST | `/api/assignments` | List / add assignments |
| PATCH / DELETE | `/api/assignments/:id` | Mark done / delete |
| GET | `/api/attendance` | Subjects with percentage and advice |
| POST | `/api/attendance/subjects` | Add a subject |
| POST | `/api/attendance/:id/mark` | Mark present or absent |
| DELETE | `/api/attendance/:id` | Remove a subject |
| GET / POST | `/api/exams` | List / add exams |
| DELETE | `/api/exams/:id` | Delete an exam |

All routes except health and login need the header `Authorization: Bearer <token>`.

## Environment variables

Defined in `.env.example`. Copy it to `.env` (never commit `.env`).

| Variable | Purpose | Default |
|---|---|---|
| `PORT` | Backend port inside Docker | `5000` |
| `FRONTEND_PORT` | Public port of the website | `80` |
| `CORS_ORIGIN` | Only needed if the frontend is on another origin | empty |
| `DEMO_EMAIL` | Login email | `ouseph@example.com` |
| `DEMO_PASSWORD` | Login password | `campus123` (local default only) |

On the EC2 server the password is set in `~/campustrack/.env` and is not stored in the repository.

## Run locally

```bash
# 1. Run the tests
cd backend && python -m unittest discover -s tests -v && cd ..

# 2. Build and start both containers
docker compose up -d --build

# 3. Verify
docker ps
curl http://localhost/api/health
docker logs campustrack-backend
```

Open http://localhost and log in with `ouseph@example.com` and the `DEMO_PASSWORD` from your `.env` (`campus123` if you did not set one). Stop with `docker compose down`.

Build and run the images one by one:

```bash
docker build -t campustrack-backend ./backend
docker build -t campustrack-frontend ./frontend
docker network create campustrack-net
docker run -d --name backend --network campustrack-net campustrack-backend
docker run -d --name campustrack-frontend --network campustrack-net -p 80:80 campustrack-frontend
```

## CI/CD pipeline

`.github/workflows/ci-cd.yml` runs on every push to `main`:

1. **build-and-test:** runs the backend tests, builds both images with Docker Compose and smoke-tests the stack (health endpoint through Nginx, frontend page).
2. **docker-images:** logs in to Docker Hub and pushes `campustrack-backend` and `campustrack-frontend` (tags `latest` and the commit ID).
3. **deploy:** copies `docker-compose.yml` to the EC2 instance over SSH, pulls the new images, restarts the containers, then runs `docker ps` and a health check.

Required GitHub repository secrets: `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`, `EC2_HOST`, `EC2_USER`, `EC2_SSH_KEY`.

## Live deployment

- URL: `http://<EC2_PUBLIC_IP>` (replace with the address of your instance)
- Only ports 80 (HTTP) and 22 (SSH) are open in the security group.
- Setup guide: [DEPLOYMENT.md](DEPLOYMENT.md)
