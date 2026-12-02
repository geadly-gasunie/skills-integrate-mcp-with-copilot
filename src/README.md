# Mergington High School Activities API

A FastAPI application for viewing extracurricular activities and managing student
registrations.

## Features

- View available activities and their participants without logging in
- Sign up or unregister students as an authenticated teacher
- Manage teacher login sessions with HTTP-only cookies

## Getting Started

1. Install the dependencies:

   ```sh
   pip install -r requirements.txt
   ```

2. Create the local teacher credential file from a PowerShell prompt at the
   repository root. The command prompts for a username and password and prints
   a salted scrypt hash; save its output as `src/teachers.json`:

   ```powershell
   python -c "import getpass, hashlib, json, secrets; username = input('Username: '); password = getpass.getpass('Password: '); salt = secrets.token_bytes(16); print(json.dumps({'teachers': [{'username': username, 'salt': salt.hex(), 'password_hash': hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1).hex()}]}, indent=2))"
   ```

   `src/teachers.json` is ignored by Git. Keep it private and do not commit it.
   To use a credential file elsewhere, set `TEACHERS_FILE` to its path.

3. Run the application from the repository root:

   ```sh
   uvicorn src.app:app --reload
   ```

4. Open http://localhost:8000. Set `SESSION_SECRET` to a stable, private value
   of at least 32 random bytes in deployments with multiple workers or where
   sessions should survive a server restart. Set `COOKIE_SECURE=true` when
   serving the application over HTTPS.

## API Endpoints

| Method | Endpoint | Description |
| ------ | -------- | ----------- |
| GET | `/activities` | Public activity and participant list |
| POST | `/auth/login` | Log in with a configured teacher account |
| GET | `/auth/me` | Check the current login session |
| POST | `/auth/logout` | End the current login session |
| POST | `/activities/{activity_name}/signup?email=student@mergington.edu` | Teacher-only student signup |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Teacher-only student unregister |

Teacher passwords are never stored in plaintext. Login uses the salted scrypt
hashes in the local credential file, and the server rejects registration
changes unless the request has a valid teacher session.

## Data Model

Activities and participant lists are held in memory and reset when the server
restarts. Student emails identify participants. Teacher credentials are stored
separately in the ignored local `teachers.json` file.
