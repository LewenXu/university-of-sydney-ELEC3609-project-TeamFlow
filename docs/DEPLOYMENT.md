# A3 deployment on Ubuntu EC2

This deployment runs Nginx and uWSGI directly on Ubuntu using systemd. Nginx
serves the built React application and static/media files, terminates HTTPS,
and forwards `/api/` and `/services/` to uWSGI on `127.0.0.1:8000`.
The existing Docker Compose setup remains a local HTTP demo, not the A3 setup.

The working branch is `feat/a3-deployment`. This is not a declaration of the
final submission branch: merge to `main` before submission, or explicitly name
the final branch in BOTH the repository README and the A3 report as permitted by the brief.

The supplied instance details identify Elastic IP `34.207.11.83` in `us-east-1`,
with Ubuntu 24.04 LTS, a t2.micro instance, 1 vCPU, 1 GiB RAM and 8 GiB gp3 EBS.
These details come from the supplied report screenshot; verify them in AWS for
final report evidence. The intended HTTPS URL is `https://34.207.11.83/` once a
trusted certificate is installed. Supplying the address does not verify uptime,
HTTPS, or the report screenshot's claim about five concurrent users.

## 1 Prepare the instance and source

Use the AWS Learner Lab. Record the actual Ubuntu version, instance type,
CPU, RAM and EBS capacity for the report. This guide targets Ubuntu 24.04 LTS
with Python 3.12. Other Ubuntu releases require checking Python compatibility.

Allow inbound TCP 22 from your own public IP, and TCP 80/443 for website visitors.
Record outbound rules too. Do not expose port 8000. SSH with the AWS private key
from your computer; never copy the private key onto EC2. Verify public-key login
works before disabling SSH password and keyboard-interactive authentication.
Use `sudo sshd -t` and `sudo sshd -T` to check the effective configuration; retain
the existing connection while testing a second key-based login.

The repository must be at `/srv/teamflow` for the supplied service configuration.
If your existing clone is elsewhere, move that clone once (adjust its current
path), then use `git pull` for subsequent updates:

```bash
sudo mv "$HOME/Thu-13-16-Group09" /srv/teamflow
sudo chown -R ubuntu:ubuntu /srv/teamflow
cd /srv/teamflow
git fetch origin
git switch feat/a3-deployment
git pull --ff-only
sudo apt update
sudo apt install -y python3-venv python3-dev build-essential nginx sqlite3 snapd rsync
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-production.txt
```

Push the local branch before trying to fetch it on EC2. Never reuse a virtual
environment copied from macOS. uWSGI is compiled on Linux; build tools are needed.

Install Node.js 22.12+ (or another version supported by the frontend) using an
[official Node.js installation option](https://nodejs.org/en/download).
Check `node --version` and `npm --version`; the default Ubuntu Node package may
be too old. Build the frontend as the deployment user, not root:

```bash
cd /srv/teamflow/frontend
npm ci
npm run build
```

On a small instance, the frontend build and uWSGI compilation may exceed available
RAM or disk. If so, build React locally using `npm ci` and `npm run build`, transfer
only `frontend/dist/` to the same directory on EC2, and record that build method.
Keep the local build and the deployed backend at the same Git revision.

## 2 Create the runtime directories and environment

The deployment user owns the source and virtual environment. A separate account
runs Django; Nginx can read published assets but cannot read the database directory.

```bash
id teamflow >/dev/null 2>&1 || sudo useradd --system --gid www-data --home-dir /var/lib/teamflow --shell /usr/sbin/nologin teamflow
sudo install -d -o teamflow -g www-data -m 700 /var/lib/teamflow /var/cache/teamflow
sudo install -d -o root -g root -m 755 /var/www/teamflow /var/www/letsencrypt
sudo install -d -o teamflow -g www-data -m 750 /var/www/teamflow/static /var/www/teamflow/media
sudo install -d -o root -g root -m 755 /var/www/teamflow/frontend
sudo rsync -a --delete --chown=root:root --chmod=D755,F644 /srv/teamflow/frontend/dist/ /var/www/teamflow/frontend/
sudo install -d -o root -g root -m 700 /etc/teamflow
sudo install -o root -g root -m 600 /srv/teamflow/deploy/ec2/production.env.example /etc/teamflow/teamflow.env
sudo install -o root -g root -m 755 /srv/teamflow/deploy/ec2/manage.sh /usr/local/sbin/teamflow-manage
```

Generate the Django secret directly into the protected file, without printing
the secret or including its value in shell history:

```bash
sudo /srv/teamflow/.venv/bin/python - <<'PY'
from pathlib import Path
import secrets
path = Path('/etc/teamflow/teamflow.env')
text = path.read_text()
text = text.replace('DJANGO_SECRET_KEY=replace-with-a-long-random-secret',
                    'DJANGO_SECRET_KEY=' + secrets.token_urlsafe(64))
path.write_text(text)
path.chmod(0o600)
PY
sudoedit /etc/teamflow/teamflow.env
```

The example already uses `DJANGO_ALLOWED_HOSTS=34.207.11.83` and
`FRONTEND_ORIGINS=https://34.207.11.83`. Hosts have no scheme; origins include
`https://`. Update both if the public address changes. Keep this file outside Git. Keep simple `KEY=value` assignments compatible with
both systemd's EnvironmentFile and the management helper. Do not put passwords in
command arguments, screenshots, or committed configuration.

The settings support production DB, cache, static and media paths without
hardcoding EC2 paths into local development. Production startup rejects missing
secrets, missing hosts/origins, debug mode, and disabled HTTPS safeguards.

## 3 Initialise the application

```bash
sudo teamflow-manage migrate --noinput
sudo teamflow-manage collectstatic --noinput
sudo teamflow-manage check --deploy
sudo teamflow-manage create_web_admin
```

For this IP-only deployment, Django may report `security.W005` and
`security.W021`: subdomain HSTS and preload are deliberately disabled because the
address is an IP literal. Review the entire output and resolve any other findings;
these two warnings do not mean that HTTPS or secure cookies can be disabled.

The last command prompts for credentials and validates the password without
echoing it. It creates an administrator for `/control/login`, not a developer
superuser. Create teams and other application data through the website after
launch. `seed_demo` is blocked in production because its passwords are public.
Do not copy the development database with demo accounts onto EC2.

For an existing production database, make a protected backup before migration.
Check existing privileged accounts and replace any weak or publicly documented
passwords using the interactive `sudo teamflow-manage changepassword EMAIL`.
Do not reinstall `production.env.example` over an existing environment during
updates; doing so would replace the deployed configuration and secret.

## 4 Configure HTTPS and Nginx

This setup uses a publicly trusted certificate for the Elastic IP itself.
Let's Encrypt supports IP certificates using its six-day `shortlived` profile.
Certbot must be version 5.4 or newer for IP validation with the webroot plugin.
Use the current Certbot snap instead of Ubuntu 24.04's older apt package:

```bash
sudo snap install --classic certbot
/snap/bin/certbot --version
```

If an apt-installed Certbot already exists, follow the official migration guide
and remove the conflicting apt package first. All commands below use the explicit
snap executable. Do not use `certbot --nginx` for IP issuance; this procedure uses
`certonly --webroot` and explicitly installs the Nginx configuration.

Confirm the Elastic IP is associated with this instance and port 80 is reachable
from the Internet. No DNS record is needed for IP certificate validation. Install
the temporary ACME-only HTTP site:

```bash
sudo install -m 644 /srv/teamflow/deploy/ec2/nginx-bootstrap.conf /etc/nginx/sites-available/teamflow
sudo ln -sfn /etc/nginx/sites-available/teamflow /etc/nginx/sites-enabled/teamflow
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl enable --now nginx
sudo systemctl reload nginx
sudo /snap/bin/certbot certonly --webroot -w /var/www/letsencrypt --preferred-profile shortlived --ip-address 34.207.11.83 --cert-name 34.207.11.83
```

Complete Certbot's interactive prompts. Then install the final HTTPS configuration:

```bash
sudo install -m 644 /srv/teamflow/deploy/ec2/nginx-log-format.conf /etc/nginx/conf.d/teamflow-log-format.conf
sudo install -m 644 /srv/teamflow/deploy/ec2/nginx.conf /etc/nginx/sites-available/teamflow
sudo nginx -t
sudo systemctl reload nginx
sudo install -d -m 755 /etc/letsencrypt/renewal-hooks/deploy
sudo tee /etc/letsencrypt/renewal-hooks/deploy/reload-nginx >/dev/null <<'SH'
#!/bin/sh
set -eu
/usr/sbin/nginx -t
/usr/bin/systemctl reload nginx
SH
sudo chmod 755 /etc/letsencrypt/renewal-hooks/deploy/reload-nginx
sudo snap services certbot
sudo systemctl list-timers --all
sudo /snap/bin/certbot renew --dry-run --run-deploy-hooks
```

The snap supplies automatic renewal. Confirm its renewal job is enabled and
scheduled in the service/timer output, and resolve failures before marking.
The deploy hook reloads Nginx after successful renewal. With a six-day certificate,
a disabled timer or a stopped Learner Lab can lead to expiry quickly. Check the
actual expiry with `sudo /snap/bin/certbot certificates` after restarting the lab;
renew an expired certificate before testing the site. The final site must use a
publicly trusted certificate, not a staging certificate or a browser exception.

Nginx serves only `/var/www/teamflow/frontend`, `/static/`, and `/media/`.
It does not publish `/srv/teamflow`, `/etc`, or the database. Sensitive filename
extensions and dotfiles are rejected. Media is served as binary content rather
than executable HTML. Nginx replaces forwarded headers before sending requests
to the loopback-only backend. This trust boundary is required by Django's
`SECURE_PROXY_SSL_HEADER` setting.

HSTS initially uses one hour without subdomains/preload. Keep the Nginx HSTS header
and Django's `TEAMFLOW_HSTS_SECONDS` aligned if changing this policy. Browsers do not apply HSTS policies to IP literals, so do not claim browser HSTS
enforcement for this IP URL. The HTTP redirect, certificate validation, secure
cookies and CSRF must still be verified on the real HTTPS address.

## 5 Enable uWSGI and verify reboot recovery

```bash
sudo install -m 644 /srv/teamflow/deploy/ec2/teamflow.service /etc/systemd/system/teamflow.service
sudo systemctl daemon-reload
sudo systemctl enable --now teamflow
sudo systemctl status teamflow nginx --no-pager
curl --fail https://34.207.11.83/api/health/
sudo journalctl -u teamflow -n 50 --no-pager
```

uWSGI has two worker processes and three threads per worker. This provides six
request slots, but does not prove five active users work correctly. Measure the
actual application under concurrent use; SQLite still serialises writes.
The service restarts after a failure, and systemd starts it after reboot.

Reboot during a planned test, reconnect, and check the services and HTTPS website
without manually starting them. Save the actual results for Deployment Q5.
Use `sudo ss -lntp` to confirm port 8000 only listens on `127.0.0.1`.

The terminal database tool required for marking is available as:

```bash
sudo -u teamflow sqlite3 /var/lib/teamflow/teamflow.sqlite3
```

Use `.tables`, `.schema core_team` and read-only SQL queries for the demo.
Verify `sudo stat -c '%a %U:%G %n' /var/lib/teamflow /var/lib/teamflow/teamflow.sqlite3`.
The directory must be mode 700; files created through the service/helper inherit
umask 0077. Nginx's user must not be able to read the database.

## 6 Update from your local branch

Locally, commit only the intended files and push `feat/a3-deployment`. On EC2:

```bash
cd /srv/teamflow
git status --short
git pull --ff-only
.venv/bin/python -m pip install -r requirements-production.txt
sudo systemctl stop teamflow
sudo -u teamflow sqlite3 /var/lib/teamflow/teamflow.sqlite3 ".backup '/var/lib/teamflow/before-update.sqlite3'"
sudo chmod 600 /var/lib/teamflow/before-update.sqlite3
sudo teamflow-manage migrate --noinput
sudo teamflow-manage collectstatic --noinput
sudo teamflow-manage check --deploy
cd frontend
npm ci
npm run build
sudo rsync -a --delete --chown=root:root --chmod=D755,F644 dist/ /var/www/teamflow/frontend/
sudo systemctl start teamflow
```

This simple update procedure has downtime. If a command fails, resolve it before
starting the new version. Keep backups private and do not delete the database.
If service, Nginx, or helper files changed, reinstall the relevant configuration,
verify the IP and certificate paths, run `nginx -t`/`systemctl daemon-reload` as appropriate,
and restart/reload the affected service. `git pull` alone does not install those
files or rebuild frontend assets.

## 7 Evidence still needed on the actual instance

Local checks cannot verify EC2 security groups, SSH settings, a trusted certificate,
certificate renewal, file ownership, Linux service startup, or application
performance after reboot. Do not report these as passed before testing.

For the report and live demo, collect:

- Deployment Q1: instance specifications, resource choice and AWS screenshot.
- Deployment Q2: inbound/outbound rules, request flow and HTTPS access.
- Deployment Q3: production settings with secrets hidden, uWSGI workers/listener.
- Deployment Q4: Nginx config, loaded static assets, and simultaneous operation
  from at least five independent user sessions. Include authenticated reads and
  mutations appropriate to their roles; document timing, errors and outcomes.
- Deployment Q5: enabled services, uptime and successful access after reboot.
- Security Q1: SQLite ownership/modes and terminal database access.
- Security Q2: DEBUG=False, safe error responses and protected server logs.
- Security Q3: strong admin credentials, rejected JWT/cookie tampering and
  unauthorised actions, XSS/SQLi/CSRF protections, denied source/sensitive paths.
- Security Q4: effective SSH configuration, successful key login, no AWS private
  key stored on EC2, and no passwords supplied in command history.

## References

- [Django production deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
- [uWSGI configuration](https://uwsgi.readthedocs.io/en/latest/Configuration.html)
- [uWSGI under systemd](https://uwsgi.readthedocs.io/en/latest/Systemd.html)

- [Let's Encrypt IP certificate instructions and Certbot version requirements](https://letsencrypt.org/2026/03/11/shorter-certs-certbot/)
- [Official Certbot snap installation and renewal instructions](https://certbot.eff.org/instructions?ws=nginx&os=snap)
