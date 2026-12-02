"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

from fastapi import FastAPI, HTTPException
from fastapi import Depends, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
import base64
import binascii
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path
import secrets
import time

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

logger = logging.getLogger(__name__)
teacher_credentials_file = Path(
    os.environ.get("TEACHERS_FILE", Path(__file__).with_name("teachers.json"))
)
session_secret = os.environ.get("SESSION_SECRET", secrets.token_urlsafe(32)).encode()
session_cookie_name = "teacher_session"
session_lifetime_seconds = 8 * 60 * 60
scrypt_n = 2**14
scrypt_r = 8
scrypt_p = 1
scrypt_salt_length = 16
scrypt_hash_length = 64

# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=os.path.join(Path(__file__).parent,
          "static")), name="static")

# In-memory activity database
activities = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


class TeacherLogin(BaseModel):
    username: str
    password: str


def load_teacher_credentials():
    try:
        with teacher_credentials_file.open(encoding="utf-8") as credentials_file:
            data = json.load(credentials_file)
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=503,
            detail="Teacher authentication is not configured"
        ) from error
    except json.JSONDecodeError as error:
        logger.exception("Teacher credential file contains invalid JSON")
        raise HTTPException(
            status_code=500,
            detail="Teacher credential configuration is invalid"
        ) from error

    teachers = data.get("teachers") if isinstance(data, dict) else None
    if not isinstance(teachers, list):
        raise HTTPException(
            status_code=500,
            detail="Teacher credential configuration is invalid"
        )

    credentials = {}
    for teacher in teachers:
        if not isinstance(teacher, dict):
            raise HTTPException(
                status_code=500,
                detail="Teacher credential configuration is invalid"
            )

        username = teacher.get("username")
        salt_hex = teacher.get("salt")
        password_hash_hex = teacher.get("password_hash")
        if not all(isinstance(value, str) and value for value in
                   (username, salt_hex, password_hash_hex)):
            raise HTTPException(
                status_code=500,
                detail="Teacher credential configuration is invalid"
            )

        try:
            salt = bytes.fromhex(salt_hex)
            password_hash = bytes.fromhex(password_hash_hex)
        except ValueError as error:
            raise HTTPException(
                status_code=500,
                detail="Teacher credential configuration is invalid"
            ) from error
        if len(salt) != scrypt_salt_length or len(password_hash) != scrypt_hash_length:
            raise HTTPException(
                status_code=500,
                detail="Teacher credential configuration is invalid"
            )
        credentials[username] = (salt, password_hash)

    return credentials


def create_session_token(username: str) -> str:
    payload = json.dumps({
        "username": username,
        "expires": int(time.time()) + session_lifetime_seconds
    }, separators=(",", ":")).encode()
    encoded_payload = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    signature = hmac.new(
        session_secret, encoded_payload.encode(), hashlib.sha256
    ).hexdigest()
    return f"{encoded_payload}.{signature}"


def get_session_username(token: str):
    try:
        encoded_payload, signature = token.split(".", 1)
        expected_signature = hmac.new(
            session_secret, encoded_payload.encode(), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(signature, expected_signature):
            return None

        payload_bytes = base64.urlsafe_b64decode(
            encoded_payload + "=" * (-len(encoded_payload) % 4)
        )
        payload = json.loads(payload_bytes)
    except (ValueError, UnicodeDecodeError, binascii.Error):
        return None

    if not isinstance(payload, dict):
        return None
    username = payload.get("username")
    expires = payload.get("expires")
    if (not isinstance(username, str) or not isinstance(expires, int) or
            expires <= time.time()):
        return None
    return username


def get_current_teacher(request: Request):
    token = request.cookies.get(session_cookie_name)
    username = get_session_username(token) if token else None
    if not username or username not in load_teacher_credentials():
        raise HTTPException(status_code=401, detail="Teacher login required")
    return username


@app.post("/auth/login")
def login_teacher(login: TeacherLogin, response: Response):
    credentials = load_teacher_credentials()
    teacher_credentials = credentials.get(login.username)
    if not teacher_credentials:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    salt, expected_hash = teacher_credentials
    actual_hash = hashlib.scrypt(
        login.password.encode(),
        salt=salt,
        n=scrypt_n,
        r=scrypt_r,
        p=scrypt_p,
        dklen=scrypt_hash_length
    )
    if not hmac.compare_digest(actual_hash, expected_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    response.set_cookie(
        key=session_cookie_name,
        value=create_session_token(login.username),
        max_age=session_lifetime_seconds,
        httponly=True,
        secure=os.environ.get("COOKIE_SECURE", "").lower() == "true",
        samesite="strict",
        path="/"
    )
    return {"message": "Logged in"}


@app.get("/auth/me")
def get_teacher_session(request: Request):
    token = request.cookies.get(session_cookie_name)
    username = get_session_username(token) if token else None
    if username and username not in load_teacher_credentials():
        username = None
    return {"authenticated": bool(username), "username": username}


@app.post("/auth/logout")
def logout_teacher(response: Response):
    response.delete_cookie(
        key=session_cookie_name,
        httponly=True,
        secure=os.environ.get("COOKIE_SECURE", "").lower() == "true",
        samesite="strict",
        path="/"
    )
    return {"message": "Logged out"}


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    return activities


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(
    activity_name: str,
    email: str,
    current_teacher: str = Depends(get_current_teacher)
):
    """Sign up a student for an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is not already signed up
    if email in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is already signed up"
        )

    # Add student
    activity["participants"].append(email)
    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(
    activity_name: str,
    email: str,
    current_teacher: str = Depends(get_current_teacher)
):
    """Unregister a student from an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is signed up
    if email not in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is not signed up for this activity"
        )

    # Remove student
    activity["participants"].remove(email)
    return {"message": f"Unregistered {email} from {activity_name}"}
