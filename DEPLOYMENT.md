# CampusTrack: Complete Setup and Deployment Guide (Windows)

Do the steps in order. Every step ends with a check. Do not move on until the check passes.
You need your **own** GitHub, Docker Hub and AWS accounts. Do every step yourself so you can explain it during evaluation.

## Part 0: Tools

| Tool | Check in Command Prompt | If missing |
|---|---|---|
| Docker Desktop (running) | `docker --version` and `docker compose version` | Install, start it, wait for "Engine running" |
| Python 3.12+ | `python --version` | Install from python.org (tick "Add to PATH") |
| Git | `git --version` | Install Git for Windows |
| OpenSSH | `ssh -V` | Built into Windows 10/11 |

```
git config --global user.name "Your Name"
git config --global user.email "your-github-email"
```

## Part 1: Test locally

Open the `campustrack` folder in your IDE and open its terminal.

```
cd backend
python -m unittest discover -s tests -v
cd ..
copy .env.example .env
docker compose up -d --build
docker ps
```

Check: the tests print `OK`, `docker ps` shows `campustrack-frontend` and `campustrack-backend`. Open http://localhost, log in with `ouseph@example.com` and the `DEMO_PASSWORD` from `.env` (edit `.env` and set one, for example `DEMO_PASSWORD=Campus2026`, then run `docker compose up -d`). Add an assignment, mark attendance, add an exam. Stop with `docker compose down`.
If port 80 is busy, set `FRONTEND_PORT=8080` in `.env` and use http://localhost:8080.

## Part 2: GitHub

1. On github.com create a new **public** repository with no README, for example `campustrack-devops`.
2. In the project folder:

```
git init
git add .
git status
```
Check: `.env` is not listed (only `.env.example`).
```
git commit -m "feat: add CampusTrack frontend, backend and Docker setup"
git branch -M main
git remote add origin https://github.com/<username>/<repo>.git
git push -u origin main
```
If Git asks for a password, use a personal access token (GitHub > Settings > Developer settings > Personal access tokens). The first workflow run will fail because the secrets do not exist yet. That is expected.

## Part 3: Docker Hub token

On hub.docker.com: avatar > Account settings > Personal access tokens > Generate new token. Description `campustrack-actions`, permission **Read & Write**. Copy the token immediately (it is shown once) and note your Docker Hub **username** (not your email).

## Part 4: AWS network

Choose one region (top right of the console) and use it for everything.

1. Open **VPC > Your VPCs > Create VPC** and choose **VPC and more**. Set:
   - Name tag auto-generation: `campustrack`
   - IPv4 CIDR: `10.0.0.0/16`
   - Number of Availability Zones: 1
   - Public subnets: 1, private subnets: 0
   - NAT gateways: None, VPC endpoints: None
2. Click **Create VPC** and wait for every item to show a green tick. This builds the VPC, public subnet, route table and internet gateway for you.
3. Open the new public subnet, Actions > Edit subnet settings, and tick **Enable auto-assign public IPv4 address**.
4. Go to **Security groups > Create security group**: name `campustrack-sg`, description `CampusTrack web and SSH`, VPC = **your new campustrack VPC** (not the default one). Inbound rules:

| Type | Port | Source |
|---|---|---|
| SSH | 22 | Anywhere-IPv4 `0.0.0.0/0` |
| HTTP | 80 | Anywhere-IPv4 `0.0.0.0/0` |

Do not open port 5000.
Check: the VPC's Resource map shows the subnet, route table and internet gateway connected, and the security group's VPC ID matches your new VPC.

## Part 5: EC2 server

1. **EC2 > Launch instances.** Name `campustrack-server`, AMI **Ubuntu Server 24.04 LTS**, type `t3.micro` (choose the free-tier eligible one if marked).
2. Key pair: create `campustrack-key` (RSA, `.pem`). Keep the file safe, for example in `C:\keys\`, and never put it in the project folder.
3. Network settings > Edit: your campustrack VPC, the public subnet, auto-assign public IP **Enable**, and **Select existing security group** > `campustrack-sg`.
4. Launch. Check: state Running and **3/3 checks passed** (wait a few minutes).
5. Optional but recommended: **EC2 > Elastic IPs > Allocate** and associate it with the instance, so the address does not change. Note the IP. It is `<EC2_IP>` below.

## Part 6: Prepare the server

Open the instance and click **Connect > EC2 Instance Connect > Connect** (browser terminal). Then run (replace username and repo):

```
curl -fsSLO https://raw.githubusercontent.com/<username>/<repo>/main/deploy/ec2-setup.sh
bash ec2-setup.sh
```
Press Enter for port 80 and choose a login password (8 or more letters and numbers). **Write this password down**: it is the website's login password. Close the terminal tab and connect again.
Check: `docker --version`, `docker compose version` and `ls ~/campustrack/.env` all work, and `docker ps` shows an empty table without errors.

To connect from your own computer instead:
```
icacls "C:\keys\campustrack-key.pem" /inheritance:r
icacls "C:\keys\campustrack-key.pem" /grant:r "%username%:R"
ssh -i "C:\keys\campustrack-key.pem" ubuntu@<EC2_IP>
```

## Part 7: GitHub secrets

Repository > Settings > Secrets and variables > Actions > New repository secret:

| Secret | Value |
|---|---|
| `DOCKERHUB_USERNAME` | your Docker Hub username |
| `DOCKERHUB_TOKEN` | the token from Part 3 |
| `EC2_HOST` | `<EC2_IP>` |
| `EC2_USER` | `ubuntu` |
| `EC2_SSH_KEY` | the full text of the `.pem` file (open in Notepad, copy everything including the BEGIN and END lines) |

## Part 8: Run the pipeline

1. Actions tab > open the failed run > **Re-run all jobs**.
2. When `docker-images` is green, go to Docker Hub > Repositories and set `campustrack-backend` and `campustrack-frontend` to **Public**.
3. Re-run the workflow so `deploy` can pull the images.

Check: three green jobs (`build-and-test`, `docker-images`, `deploy`). The deploy log ends with a `docker ps` table and `{"status": "ok", ...}`.

## Part 9: Verify and collect evidence

1. Open `http://<EC2_IP>` (http, not https). The login page says "Server status: online".
2. Log in with `ouseph@example.com` and the password from Part 6. Test every tab: add and complete an assignment, mark attendance Present/Absent, add and delete an exam.
3. In the EC2 terminal run `docker ps` and `docker logs campustrack-backend`.
4. Screenshots to take: the running app with the address bar visible, `docker ps` on EC2, the green Actions run, the VPC resource map, the security group inbound rules, the EC2 instance running.

## Part 10: CI/CD demonstration (required)

Record the screen with the browser address bar visible. Edit the tagline in `frontend/public/index.html` (for example `Assignments, attendance and exams in one place.`), then:
```
git add .
git commit -m "feat: update login page tagline"
git push origin main
```
Show the workflow running in the Actions tab, then refresh the site (Ctrl+F5) to show the new text.

## Part 11: Finish

Put your live URL in `README.md` (replace `<EC2_PUBLIC_IP>`), commit and push. Submit: repository URL, Actions run, live URL with login details, app screenshot, `docker ps` screenshot and the recording.
After grading, terminate the instance and release the Elastic IP so you are not charged.

## Troubleshooting

| Problem | Fix |
|---|---|
| `docker` cannot connect to the daemon | Start Docker Desktop and wait for "Engine running" |
| Security group missing when launching | It was created in the wrong VPC. Recreate it in the campustrack VPC |
| SSH or deploy times out | Port 22 closed, no route to the internet gateway, or no public IP on the instance |
| `pull access denied` in deploy | The Docker Hub repositories are still private |
| `Permission denied (publickey)` | `EC2_SSH_KEY` is incomplete. Paste the whole `.pem` file again |
| `$'\r': command not found` running the setup script | Run `sed -i 's/\r$//' ec2-setup.sh` and run it again |
| Login fails on the live site | Use the password chosen in Part 6, not the one in your local `.env` |
| Page loads but no data | `docker logs campustrack-backend` and open `http://<EC2_IP>/api/health` |
