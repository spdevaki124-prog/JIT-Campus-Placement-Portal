# JIT Campus Placement Portal

Flask, SQLAlchemy, Jinja, CSS and JavaScript. The application starts empty. No default credentials, sample drives or role switcher are included. Use the placement-portal directory for all commands.

## Local use

Use a supported Python version such as 3.12. On the original Mac the virtual environment is already installed. For a new checkout run

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt

Start with `./run-local.sh` and visit http://127.0.0.1:8080. The script applies pending migrations and binds Gunicorn to loopback. Local mode uses instance/portal.db, a local secret file and in-memory rate limits. Keep instance/ private. Never enable PORTAL_LOCAL on a public server.

## First accounts

In another terminal, change to the project directory. Substitute actual email addresses and names. Passwords are prompted privately and require 12–128 characters.

    PORTAL_LOCAL=1 .venv/bin/flask account Officer office@example.org --name "Placement Officer"
    PORTAL_LOCAL=1 .venv/bin/flask account Company hiring@example.org --name "Company name"

Only server operators can provision privileged accounts. Confirm the identity of each recruiter before provisioning. For password recovery, verify ownership offline, run the same command with the existing role and email and confirm the reset. For students use role Student. Existing sessions are invalidated. Deliver credentials privately and ask recipients to change them in Profile.

1. Students register on /register and add skills and portfolio information in Profile.
2. Officers check email ownership, USN, branch and CGPA against college records before verifying in Directory. Email verification is manual. Editing academic details requires verification again. Disabling access revokes sessions. Existing applications retain a link to the current profile.
3. Companies complete their profiles and publish drives. Officers can post for an active company. Each drive supports one branch or all branches. The deadline is inclusive in India time.
4. Verified eligible students apply once per drive. Companies review their applicants, and officers oversee all applications. Status changes appear in Applications. Officers manage announcements.

Review BRANCHES in models.py against the institute catalogue before launch. Coordinate corrections of duplicate or disputed USNs with the server operator. The portal has no automated email service.

## Verification

    .venv/bin/python -m unittest discover -s tests
    PORTAL_LOCAL=1 .venv/bin/flask db check

The workflow test uses a separate in-memory SQLite database. For optional Chrome checks with the local server running, install playwright in the development environment and run `.venv/bin/python tests/browser.py` on macOS. No browser dependencies are required by the server.

## Production staging and deployment

Docker Compose includes MySQL 8.4, Redis and Gunicorn. It requires a separate HTTPS reverse proxy on the host. Use a private staging environment first. Set PORTAL_HOST to the bare DNS hostname. Generate three independent random hex values using `openssl rand -hex 32` for SECRET_KEY, MYSQL_PASSWORD and MYSQL_ROOT_PASSWORD. Supply through protected environment variables or a private .env file with permissions 600. Never commit secrets. Keep the same SECRET_KEY across workers and restarts.

    docker compose config --quiet
    docker compose build
    docker compose run --rm portal flask db upgrade
    docker compose run --rm portal flask account Officer office@example.org --name "Placement Officer"
    docker compose up -d
    docker compose ps

Use the same account command with Company for recruiters. Configure the HTTPS proxy to forward the original Host to 127.0.0.1:8000, overwrite X-Forwarded-For with the client IP and set X-Forwarded-Proto to https. The Compose configuration trusts exactly one proxy. Keep Gunicorn, MySQL and Redis inaccessible to public clients. Redirect HTTP to HTTPS. Check /health over HTTPS for database connectivity. Verify login throttling separately to exercise Redis.

Before accepting personal data, test migrations and all roles against staging MySQL, confirm HTTPS and session cookies, review dependencies and access controls, establish backup and restore procedures, and agree on data retention and account recovery with the institute. Back up MySQL before schema upgrades. Do not remove the database volume during upgrades.
