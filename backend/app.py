import os
import random
import smtplib
import sqlite3
import urllib.parse
import urllib.request
import base64
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from functools import wraps

from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from guide_backend import guide_bp, init_guide_backend

BASE_DIR = Path(__file__).resolve().parent.parent

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static")
)
CORS(app)
app.secret_key = os.environ.get("HAPPY_ROUTES_SECRET_KEY", "happy-routes-dev-secret")
app.register_blueprint(guide_bp)

DB_PATH = BASE_DIR / "happy_routes.db"
SAFETY_PROMPT_INTERVAL_SECONDS = int(os.environ.get("SAFETY_PROMPT_INTERVAL_SECONDS", "120"))
SAFETY_RESPONSE_TIMEOUT_SECONDS = int(os.environ.get("SAFETY_RESPONSE_TIMEOUT_SECONDS", "15"))
SENDER_EMAIL = os.environ.get("HAPPY_ROUTES_SENDER_EMAIL", "hansikacse117@gmail.com").strip()
SENDER_APP_PASSWORD = os.environ.get("HAPPY_ROUTES_APP_PASSWORD", "rpullrddhfnnkaqx").strip()
SOS_GMAIL_SENDER = os.environ.get("SOS_GMAIL_SENDER", "hansikacse117@gmail.com").strip()
SOS_GMAIL_PASSWORD = os.environ.get("SOS_GMAIL_PASSWORD", "rpullrddhfnnkaqx").strip()
SOS_ADMIN_EMAIL = os.environ.get("SOS_ADMIN_EMAIL", "hansikacse117@gmail.com").strip()
SOS_ADMIN_CALL_NUMBER = os.environ.get("SOS_ADMIN_CALL_NUMBER", "").strip()
CALLMEBOT_API_KEY = os.environ.get("CALLMEBOT_API_KEY", "").strip()
SOS_WHATSAPP_ALERT_NUMBER = os.environ.get("SOS_WHATSAPP_ALERT_NUMBER", "").strip()
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "").strip()
otp_storage = {}


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS safety_monitoring (
            user_id               INTEGER PRIMARY KEY,
            is_active             INTEGER NOT NULL DEFAULT 0,
            activated_at          TEXT,
            next_prompt_at        TEXT,
            prompt_started_at     TEXT,
            response_deadline_at  TEXT,
            awaiting_response     INTEGER NOT NULL DEFAULT 0,
            last_safe_at          TEXT,
            auto_sos_sent_at      TEXT,
            last_known_latitude   REAL,
            last_known_longitude  REAL,
            last_known_accuracy   REAL,
            last_location_at      TEXT,
            stay_name             TEXT,
            destination           TEXT,
            updated_at            TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name        TEXT NOT NULL,
            email            TEXT UNIQUE NOT NULL,
            username         TEXT UNIQUE NOT NULL,
            password         TEXT NOT NULL,
            phone            TEXT NOT NULL,
            aadhaar          TEXT NOT NULL,
            guardian_name    TEXT NOT NULL,
            guardian_age     INTEGER NOT NULL,
            guardian_aadhaar TEXT NOT NULL,
            guardian_phone   TEXT NOT NULL,
            guardian_email   TEXT NOT NULL,
            created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()
    init_guide_backend(DB_PATH)


def utcnow():
    return datetime.utcnow()


def isoformat_or_none(value):
    return value.isoformat(timespec="seconds") if value else None


def parse_iso_datetime(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def get_safety_prompt_interval():
    return max(1, SAFETY_PROMPT_INTERVAL_SECONDS)


def get_safety_response_timeout():
    return max(1, SAFETY_RESPONSE_TIMEOUT_SECONDS)


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def generate_otp():
    return str(random.randint(100000, 999999))


def send_otp_via_smtp(recipient_email, otp_code, recipient_name="Traveler"):
    if not SENDER_EMAIL or not SENDER_APP_PASSWORD:
        return False, "OTP email is not configured yet. Set HAPPY_ROUTES_SENDER_EMAIL and HAPPY_ROUTES_APP_PASSWORD."

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = "Happy Routes - Your OTP Verification Code"
        msg["From"] = f"Happy Routes <hansikacse117@gmail.com>"
        msg["To"] = recipient_email

        html_body = f"""
        <!DOCTYPE html>
        <html>
        <body style="margin:0;padding:0;background:#faf7f2;font-family:Arial,sans-serif;">
          <table width="100%%" cellpadding="0" cellspacing="0" style="background:#faf7f2;padding:40px 20px;">
            <tr>
              <td align="center">
                <table width="520" cellpadding="0" cellspacing="0" style="background:#ffffff;border-radius:20px;border:1px solid #e4d9c6;overflow:hidden;">
                  <tr>
                    <td style="background:#2a7c6f;padding:28px 40px;text-align:center;">
                      <h1 style="margin:0;color:#ffffff;font-size:26px;font-weight:600;">Happy Routes</h1>
                      <p style="margin:6px 0 0;color:rgba(255,255,255,0.8);font-size:13px;letter-spacing:2px;text-transform:uppercase;">Travel Smart</p>
                    </td>
                  </tr>
                  <tr>
                    <td style="padding:40px;">
                      <p style="margin:0 0 8px;font-size:15px;color:#1e1a14;">Hello <strong>{recipient_name}</strong>,</p>
                      <p style="margin:0 0 28px;font-size:14px;color:#7a7060;line-height:1.6;">Use the code below to verify your Happy Routes registration email:</p>
                      <div style="text-align:center;margin:0 0 28px;">
                        <div style="display:inline-block;background:#f7e9c0;border:2px dashed #c9941a;border-radius:16px;padding:20px 48px;">
                          <p style="margin:0 0 4px;font-size:11px;font-weight:600;letter-spacing:2px;text-transform:uppercase;color:#c9941a;">Your OTP Code</p>
                          <p style="margin:0;font-size:42px;font-weight:700;color:#1e1a14;letter-spacing:10px;font-family:monospace;">{otp_code}</p>
                        </div>
                      </div>
                      <p style="margin:0;font-size:13px;color:#7a7060;text-align:center;">This OTP is valid for a short time. Do not share it.</p>
                    </td>
                  </tr>
                </table>
              </td>
            </tr>
          </table>
        </body>
        </html>
        """

        msg.attach(MIMEText(html_body, "html"))

        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(SENDER_EMAIL, SENDER_APP_PASSWORD)
        server.sendmail(SENDER_EMAIL, recipient_email, msg.as_string())
        server.quit()
        return True, "OTP sent successfully."
    except smtplib.SMTPAuthenticationError:
        return False, "Email authentication failed. Check the configured app password."
    except Exception:
        return False, "Failed to send OTP. Please try again."


def fetch_user_profile(user_id):
    if not user_id:
        return None

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, full_name, email, username, phone,
               guardian_name, guardian_phone, guardian_email
        FROM users
        WHERE id = ?
        """,
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    return {
        "id": row[0],
        "full_name": row[1],
        "email": row[2],
        "username": row[3],
        "phone": row[4],
        "guardian_name": row[5],
        "guardian_phone": row[6],
        "guardian_email": row[7],
    }


def get_safety_monitoring_record(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT user_id, is_active, activated_at, next_prompt_at, prompt_started_at,
               response_deadline_at, awaiting_response, last_safe_at, auto_sos_sent_at,
               last_known_latitude, last_known_longitude, last_known_accuracy, last_location_at,
               stay_name, destination
        FROM safety_monitoring
        WHERE user_id = ?
        """,
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def upsert_safety_monitoring_record(
    user_id,
    *,
    is_active=None,
    activated_at=None,
    next_prompt_at=None,
    prompt_started_at=None,
    response_deadline_at=None,
    awaiting_response=None,
    last_safe_at=None,
    auto_sos_sent_at=None,
    last_known_latitude=None,
    last_known_longitude=None,
    last_known_accuracy=None,
    last_location_at=None,
    stay_name=None,
    destination=None,
):
    existing = get_safety_monitoring_record(user_id) or {}
    payload = {
        "is_active": existing.get("is_active", 0) if is_active is None else int(bool(is_active)),
        "activated_at": existing.get("activated_at") if activated_at is None else activated_at,
        "next_prompt_at": existing.get("next_prompt_at") if next_prompt_at is None else next_prompt_at,
        "prompt_started_at": existing.get("prompt_started_at") if prompt_started_at is None else prompt_started_at,
        "response_deadline_at": existing.get("response_deadline_at") if response_deadline_at is None else response_deadline_at,
        "awaiting_response": existing.get("awaiting_response", 0) if awaiting_response is None else int(bool(awaiting_response)),
        "last_safe_at": existing.get("last_safe_at") if last_safe_at is None else last_safe_at,
        "auto_sos_sent_at": existing.get("auto_sos_sent_at") if auto_sos_sent_at is None else auto_sos_sent_at,
        "last_known_latitude": existing.get("last_known_latitude") if last_known_latitude is None else last_known_latitude,
        "last_known_longitude": existing.get("last_known_longitude") if last_known_longitude is None else last_known_longitude,
        "last_known_accuracy": existing.get("last_known_accuracy") if last_known_accuracy is None else last_known_accuracy,
        "last_location_at": existing.get("last_location_at") if last_location_at is None else last_location_at,
        "stay_name": existing.get("stay_name") if stay_name is None else stay_name,
        "destination": existing.get("destination") if destination is None else destination,
    }

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO safety_monitoring
        (user_id, is_active, activated_at, next_prompt_at, prompt_started_at, response_deadline_at,
         awaiting_response, last_safe_at, auto_sos_sent_at, last_known_latitude, last_known_longitude,
         last_known_accuracy, last_location_at, stay_name, destination, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            is_active = excluded.is_active,
            activated_at = excluded.activated_at,
            next_prompt_at = excluded.next_prompt_at,
            prompt_started_at = excluded.prompt_started_at,
            response_deadline_at = excluded.response_deadline_at,
            awaiting_response = excluded.awaiting_response,
            last_safe_at = excluded.last_safe_at,
            auto_sos_sent_at = excluded.auto_sos_sent_at,
            last_known_latitude = excluded.last_known_latitude,
            last_known_longitude = excluded.last_known_longitude,
            last_known_accuracy = excluded.last_known_accuracy,
            last_location_at = excluded.last_location_at,
            stay_name = excluded.stay_name,
            destination = excluded.destination,
            updated_at = excluded.updated_at
        """,
        (
            user_id,
            payload["is_active"],
            payload["activated_at"],
            payload["next_prompt_at"],
            payload["prompt_started_at"],
            payload["response_deadline_at"],
            payload["awaiting_response"],
            payload["last_safe_at"],
            payload["auto_sos_sent_at"],
            payload["last_known_latitude"],
            payload["last_known_longitude"],
            payload["last_known_accuracy"],
            payload["last_location_at"],
            payload["stay_name"],
            payload["destination"],
            isoformat_or_none(utcnow()),
        ),
    )
    conn.commit()
    conn.close()
    return get_safety_monitoring_record(user_id)


def build_safety_monitoring_payload(record):
    return {
        "active": bool(record and record.get("is_active")),
        "awaiting_response": bool(record and record.get("awaiting_response")),
        "activated_at": (record or {}).get("activated_at"),
        "next_prompt_at": (record or {}).get("next_prompt_at"),
        "prompt_started_at": (record or {}).get("prompt_started_at"),
        "response_deadline_at": (record or {}).get("response_deadline_at"),
        "last_safe_at": (record or {}).get("last_safe_at"),
        "last_location_at": (record or {}).get("last_location_at"),
        "last_known_latitude": (record or {}).get("last_known_latitude"),
        "last_known_longitude": (record or {}).get("last_known_longitude"),
        "last_known_accuracy": (record or {}).get("last_known_accuracy"),
        "stay_name": (record or {}).get("stay_name"),
        "destination": (record or {}).get("destination"),
        "prompt_interval_seconds": get_safety_prompt_interval(),
        "response_timeout_seconds": get_safety_response_timeout(),
        "server_time": isoformat_or_none(utcnow()),
    }


def get_sos_contacts(user_profile=None):
    contacts = []
    if SOS_WHATSAPP_ALERT_NUMBER:
        contacts.append({
            "name": "Tourism Emergency Team",
            "number": SOS_WHATSAPP_ALERT_NUMBER,
            "icon": "🛟",
        })
    else:
        contacts.append({
            "name": "Tourism Emergency Team",
            "number": "Configure SOS_WHATSAPP_ALERT_NUMBER",
            "icon": "🛟",
        })

    contacts.append({
        "name": "Ambulance",
        "number": "108",
        "icon": "🚑",
    })

    if user_profile and user_profile.get("guardian_phone"):
        contacts.append({
            "name": f"Guardian: {user_profile.get('guardian_name') or 'Emergency Contact'}",
            "number": user_profile["guardian_phone"],
            "icon": "👨‍👩‍👧",
        })

    return contacts


def build_sos_email_html(user, lat, lng, accuracy, timestamp, heading):
    has_coordinates = lat is not None and lng is not None
    maps_link = f"https://maps.google.com/?q={lat},{lng}" if has_coordinates else None
    accuracy_text = f"+/-{accuracy}m" if accuracy not in (None, "", "?") else "Unavailable"
    map_section = (
        f'<a href="{maps_link}" style="display:inline-block;margin-top:18px;background:#E8002D;color:#fff;text-decoration:none;padding:10px 22px;border-radius:8px;font-weight:600">Open in Google Maps</a>'
        if maps_link else
        '<p style="margin-top:18px;font-size:13px;color:#f0f0f0">Live coordinates were unavailable when the alert was created.</p>'
    )
    return f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;background:#0f0f0f;color:#f0f0f0;border-radius:12px;overflow:hidden">
      <div style="background:#E8002D;padding:28px 32px">
        <h1 style="margin:0;font-size:30px;letter-spacing:3px;color:#fff">SOS ALERT</h1>
        <p style="margin:6px 0 0;color:rgba(255,255,255,0.8);font-size:14px">{heading} at {timestamp}</p>
      </div>
      <div style="padding:28px 32px">
        <p style="margin:0 0 18px;font-size:15px;color:#f0f0f0"><strong>{user.get('name', 'Traveler')}</strong> needs help.</p>
        <table style="width:100%;border-collapse:collapse;font-size:14px">
          <tr><td style="padding:6px 0;color:#888;width:140px">Tourist</td><td>{user.get('name','N/A')}</td></tr>
          <tr><td style="padding:6px 0;color:#888">Email</td><td>{user.get('email','N/A')}</td></tr>
          <tr><td style="padding:6px 0;color:#888">Phone</td><td>{user.get('phone','N/A')}</td></tr>
          <tr><td style="padding:6px 0;color:#888">User ID</td><td>{user.get('id','N/A')}</td></tr>
          <tr><td style="padding:6px 0;color:#888">Latitude</td><td>{lat if lat is not None else 'Unavailable'}</td></tr>
          <tr><td style="padding:6px 0;color:#888">Longitude</td><td>{lng if lng is not None else 'Unavailable'}</td></tr>
          <tr><td style="padding:6px 0;color:#888">Accuracy</td><td>{accuracy_text}</td></tr>
        </table>
        {map_section}
      </div>
    </div>
    """


def send_sos_email(recipient_email, subject, html_body):
    if not SOS_GMAIL_SENDER or not SOS_GMAIL_PASSWORD:
        return False, "SOS email is not configured."
    if not recipient_email:
        return False, "Recipient email is missing."

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = SOS_GMAIL_SENDER
        msg["To"] = recipient_email
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(SOS_GMAIL_SENDER, SOS_GMAIL_PASSWORD)
            server.sendmail(SOS_GMAIL_SENDER, recipient_email, msg.as_string())
        return True, "SOS email sent."
    except smtplib.SMTPAuthenticationError:
        return False, "SOS Gmail authentication failed."
    except Exception as exc:
        return False, f"Email error: {exc}"


def send_sos_whatsapp(user, lat, lng, accuracy, timestamp):
    if not SOS_WHATSAPP_ALERT_NUMBER or not CALLMEBOT_API_KEY:
        return False, "SOS WhatsApp is not configured."

    maps_link = f"https://maps.google.com/?q={lat},{lng}" if lat is not None and lng is not None else "Location unavailable"
    coordinates_text = f"{lat}, {lng}" if lat is not None and lng is not None else "Unavailable"
    accuracy_text = f"+/-{accuracy}m" if accuracy not in (None, "", "?") else "Unavailable"
    message = (
        f"SOS ALERT\n\n"
        f"Time: {timestamp}\n"
        f"Traveler: {user.get('name', 'Traveler')}\n"
        f"Phone: {user.get('phone', 'N/A')}\n"
        f"Email: {user.get('email', 'N/A')}\n"
        f"User ID: {user.get('id', 'N/A')}\n\n"
        f"Location: {coordinates_text}\n"
        f"Accuracy: {accuracy_text}\n"
        f"{maps_link}"
    )
    encoded_msg = urllib.parse.quote(message)
    url = (
        "https://api.callmebot.com/whatsapp.php"
        f"?phone={SOS_WHATSAPP_ALERT_NUMBER}"
        f"&text={encoded_msg}"
        f"&apikey={CALLMEBOT_API_KEY}"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp.read()
        return True, "SOS WhatsApp sent."
    except Exception as exc:
        return False, f"WhatsApp error: {exc}"


def send_sos_voice_call():
    if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER, SOS_ADMIN_CALL_NUMBER]):
        return False, "Twilio voice calling is not configured."

    twiml = "<Response><Say voice='alice'>Emergency alert. A tourist may be in danger.</Say></Response>"
    payload = urllib.parse.urlencode({
        "To": SOS_ADMIN_CALL_NUMBER,
        "From": TWILIO_FROM_NUMBER,
        "Twiml": twiml,
    }).encode()
    auth = base64.b64encode(f"{TWILIO_ACCOUNT_SID}:{TWILIO_AUTH_TOKEN}".encode()).decode()
    request_url = f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Calls.json"
    req = urllib.request.Request(
        request_url,
        data=payload,
        headers={
            "Authorization": f"Basic {auth}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
        return True, "Twilio admin voice call sent."
    except Exception as exc:
        return False, f"Twilio call error: {exc}"


def dispatch_sos_alert(user_profile, lat=None, lng=None, accuracy=None, trigger_reason="manual"):
    if not user_profile:
        return {
            "success": False,
            "message": "User profile not found.",
            "errors": ["User profile not found."],
        }

    user = {
        "id": user_profile["id"],
        "name": user_profile["full_name"],
        "email": user_profile["email"],
        "phone": user_profile["phone"],
    }
    guardian = {
        "name": user_profile.get("guardian_name"),
        "phone": user_profile.get("guardian_phone"),
        "email": user_profile.get("guardian_email"),
    }
    timestamp = datetime.now().strftime("%d %b %Y, %I:%M %p")
    heading_prefix = "Automatic safety timeout" if trigger_reason == "automatic_timeout" else "Manual emergency trigger"
    errors = []

    team_html = build_sos_email_html(user, lat, lng, accuracy, timestamp, f"{heading_prefix} for tourism team")
    guardian_html = build_sos_email_html(user, lat, lng, accuracy, timestamp, f"{heading_prefix} for guardian")

    team_email_ok, team_email_msg = send_sos_email(
        SOS_ADMIN_EMAIL,
        f"SOS ALERT - {user['name']} needs help",
        team_html,
    )
    if not team_email_ok:
        errors.append(team_email_msg)

    team_call_ok, team_call_msg = send_sos_voice_call()
    if not team_call_ok:
        errors.append(team_call_msg)

    guardian_email_ok, guardian_email_msg = send_sos_email(
        guardian.get("email"),
        f"SOS ALERT - {user['name']} needs help",
        guardian_html,
    )
    if not guardian_email_ok:
        errors.append(guardian_email_msg)

    team_whatsapp_ok, team_whatsapp_msg = send_sos_whatsapp(user, lat, lng, accuracy, timestamp)
    if not team_whatsapp_ok:
        errors.append(team_whatsapp_msg)

    overall_success = team_email_ok or team_call_ok or guardian_email_ok or team_whatsapp_ok
    return {
        "success": overall_success,
        "message": "SOS alert sent." if overall_success else "SOS alert could not be sent.",
        "team_call": team_call_ok,
        "team_email": team_email_ok,
        "guardian_email": guardian_email_ok,
        "team_whatsapp": team_whatsapp_ok,
        "user": user["name"],
        "guardian": guardian,
        "location": {"lat": lat, "lng": lng, "accuracy": accuracy},
        "contacts": get_sos_contacts(user_profile),
        "errors": errors,
    }


init_db()


def login_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("register"))
        return view_func(*args, **kwargs)
    return wrapped_view


@app.context_processor
def inject_user():
    return {
        "current_user": {
            "id": session.get("user_id"),
            "username": session.get("username"),
            "full_name": session.get("full_name"),
            "email": session.get("email"),
        }
    }


@app.after_request
def inject_safety_monitor_script(response):
    if (
        session.get("user_id")
        and response.content_type
        and response.content_type.startswith("text/html")
        and not response.direct_passthrough
    ):
        body = response.get_data(as_text=True)
        script_tag = '<script src="/static/js/safety-monitor.js"></script>'
        if "</body>" in body and script_tag not in body:
            body = body.replace("</body>", f"{script_tag}\n</body>")
            response.set_data(body)
            response.headers["Content-Length"] = len(body.encode("utf-8"))
    return response

# ─────────────────────────────────────────────
# Expanded Routes Database
# ─────────────────────────────────────────────
ROUTES_DB = {
    "Delhi-Manali": [
        {"type":"Bus",    "operator":"Volvo AC Sleeper",     "time":"22:00","arrive":"06:30","duration":"8h 30m","seat":"AC Sleeper",   "price":850,  "seats":8,  "featured":False},
        {"type":"Bus",    "operator":"Himachal Express",     "time":"20:00","arrive":"04:30","duration":"8h 30m","seat":"AC Sleeper",   "price":1200, "seats":3,  "featured":True},
        {"type":"Bus",    "operator":"Budget Seater",        "time":"06:00","arrive":"14:00","duration":"8h",    "seat":"Non-AC Seat", "price":380,  "seats":22, "featured":False},
        {"type":"Bus",    "operator":"Deluxe Semi-Sleeper",  "time":"08:00","arrive":"17:00","duration":"9h",    "seat":"Semi-Sleeper","price":620,  "seats":14, "featured":False},
        {"type":"Cab",    "operator":"Shared Cab (5 seats)", "time":"05:00","arrive":"13:00","duration":"8h",    "seat":"Shared",      "price":950,  "seats":4,  "featured":False},
        {"type":"Flight", "operator":"Air India (IXL)",      "time":"07:00","arrive":"08:10","duration":"1h 10m","seat":"Economy",     "price":4800, "seats":60, "featured":False},
        {"type":"Flight", "operator":"IndiGo",               "time":"11:00","arrive":"12:15","duration":"1h 15m","seat":"Economy",     "price":4200, "seats":45, "featured":False},
    ],
    # (rest of your ROUTES_DB remains unchanged...)
}

GENERIC_ROUTES = [
    {"type":"Bus",   "operator":"Superfast Coach",  "time":"22:00","arrive":"07:00","duration":"9h",  "seat":"AC Sleeper",  "price":1100,"seats":12,"featured":False},
    {"type":"Bus",   "operator":"Budget Seater",    "time":"06:00","arrive":"15:00","duration":"9h",  "seat":"Non-AC Seat", "price":480, "seats":30,"featured":False},
    {"type":"Train", "operator":"Express Train",    "time":"10:00","arrive":"20:00","duration":"10h", "seat":"Sleeper",     "price":550, "seats":150,"featured":False},
    {"type":"Cab",   "operator":"Outstation Cab",   "time":"Flexible","arrive":"–","duration":"Varies","seat":"Private",   "price":3200,"seats":4, "featured":False},
]

# ─────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────

@app.route("/")
@login_required
def home():
    return render_template("index.html")

@app.route("/register")
def register():
    return render_template("register.html")

@app.route("/login")
def login():
    return render_template("login.html")

@app.route("/uttarakhand")
@login_required
def uttarakhand():
    return render_template("destination_pages/uttarakhand.html")

@app.route("/kashmir")
@login_required
def kashmir():
    return render_template("destination_pages/kashmir.html")

@app.route("/punjab")
@login_required
def punjab():
    return render_template("destination_pages/punjab.html")

@app.route("/goa")
@login_required
def goa():
    return render_template("destination_pages/goa.html")

@app.route("/himachal")
@login_required
def himachal():
    return render_template("destination_pages/himachal.html")

@app.route("/kerala")
@login_required
def kerala():
    return render_template("destination_pages/kerala.html")

@app.route("/ladakh")
@login_required
def ladakh():
    return render_template("destination_pages/ladakh.html")

@app.route("/meghalaya")
@login_required
def meghalaya():
    return render_template("destination_pages/meghalaya.html")

@app.route("/rajasthan")
@login_required
def rajasthan():
    return render_template("destination_pages/rajasthan.html")

@app.route("/sikkim")
@login_required
def sikkim():
    return render_template("destination_pages/sikkim.html")

@app.route("/about-punjab")
@login_required
def about_punjab():
    return render_template("about-punjab.html")

@app.route("/about-uttarakhand")
@login_required
def about_uttarakhand():
    return render_template("about-uttarakhand.html")

@app.route("/about-kashmir")
@login_required
def about_kashmir():
    return render_template("about-kashmir.html")

@app.route("/places-punjab")
@login_required
def places_punjab():
    return render_template("places-punjab.html")

@app.route("/places-uttarakhand")
@login_required
def places_uttarakhand():
    return render_template("places-uttarakhand.html")

@app.route("/places-kashmir")
@login_required
def places_kashmir():
    return render_template("places-kashmir.html")

@app.route("/places-goa")
@login_required
def places_goa():
    return render_template("places-goa.html")

@app.route("/places-rajasthan")
@login_required
def places_rajasthan():
    return render_template("places-rajasthan.html")

@app.route("/places-kerala")
@login_required
def places_kerala():
    return render_template("places-kerala.html")

@app.route("/places-himachal")
@login_required
def places_himachal():
    return render_template("places-himachal.html")

@app.route("/places-sikkim")
@login_required
def places_sikkim():
    return render_template("places-sikkim.html")

@app.route("/places-meghalaya")
@login_required
def places_meghalaya():
    return render_template("places-meghalaya.html")

@app.route("/places-ladakh")
@login_required
def places_ladakh():
    return render_template("places-ladakh.html")

@app.route("/budget")
@login_required
def budget():
    return render_template("budget.html")

@app.route("/summary")
@login_required
def summary():
    return render_template("summary.html")

@app.route("/booking")
@login_required
def booking():
    return render_template("booking.html")

@app.route("/itinerary")
@login_required
def itinerary():
    return render_template("itinerary.html")

@app.route("/sos")
@login_required
def sos():
    user_profile = fetch_user_profile(session.get("user_id"))
    return render_template("sos.html", user_profile=user_profile, contacts=get_sos_contacts(user_profile))

@app.route("/send_otp", methods=["POST"])
def send_otp():
    data = request.get_json() or {}
    email = data.get("email", "").strip()
    name = data.get("name", "Traveler").strip() or "Traveler"

    if not email:
        return jsonify({"success": False, "message": "Email is required."})

    otp = generate_otp()
    otp_storage[email] = otp
    success, message = send_otp_via_smtp(email, otp, name)

    if success:
        return jsonify({"success": True, "message": f"OTP sent to {email}."})

    otp_storage.pop(email, None)
    return jsonify({"success": False, "message": message})


@app.route("/verify_otp", methods=["POST"])
def verify_otp():
    data = request.get_json() or {}
    email = data.get("email", "").strip()
    otp_entered = data.get("otp", "").strip()
    stored_otp = otp_storage.get(email)

    if not stored_otp:
        return jsonify({"success": False, "message": "OTP expired or not found. Please request a new one."})

    if stored_otp != otp_entered:
        return jsonify({"success": False, "message": "Incorrect OTP. Please try again."})

    verified = session.get("verified_emails", [])
    if email not in verified:
        verified.append(email)
    session["verified_emails"] = verified
    otp_storage.pop(email, None)
    return jsonify({"success": True, "message": "Email verified successfully!"})


@app.route("/submit_register", methods=["POST"])
def submit_register():
    data = request.get_json() or {}

    full_name = data.get("full_name", "").strip()
    email = data.get("email", "").strip()
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    confirm_password = data.get("confirm_password", "").strip()
    phone = data.get("phone", "").strip()
    aadhaar = data.get("aadhaar", "").strip()
    guardian_name = data.get("guardian_name", "").strip()
    guardian_age = data.get("guardian_age", 0)
    guardian_aadhaar = data.get("guardian_aadhaar", "").strip()
    guardian_phone = data.get("guardian_phone", "").strip()
    guardian_email = data.get("guardian_email", "").strip()

    if password != confirm_password:
        return jsonify({"success": False, "message": "Passwords do not match."})

    try:
        guardian_age = int(guardian_age)
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Guardian age must be a valid number."})

    if guardian_age < 18:
        return jsonify({"success": False, "message": "Guardian must be 18 years or above."})

    verified = session.get("verified_emails", [])
    if email not in verified:
        return jsonify({"success": False, "message": "Please verify your email OTP first."})
    if guardian_email not in verified:
        return jsonify({"success": False, "message": "Please verify guardian email OTP first."})

    hashed_pw = generate_password_hash(password)

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO users
            (full_name, email, username, password, phone, aadhaar,
             guardian_name, guardian_age, guardian_aadhaar, guardian_phone, guardian_email)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                full_name, email, username, hashed_pw, phone, aadhaar,
                guardian_name, guardian_age, guardian_aadhaar, guardian_phone, guardian_email
            ),
        )
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        session["verified_emails"] = []
        session["user_id"] = user_id
        session["username"] = username
        session["full_name"] = full_name
        session["email"] = email
        return jsonify({"success": True, "message": "Registration successful! Welcome to Happy Routes."})
    except sqlite3.IntegrityError as exc:
        if "email" in str(exc).lower():
            return jsonify({"success": False, "message": "This email is already registered."})
        if "username" in str(exc).lower():
            return jsonify({"success": False, "message": "This username is already taken."})
        return jsonify({"success": False, "message": "Registration failed. Please try again."})


@app.route("/submit_login", methods=["POST"])
def submit_login():
    data = request.get_json() or {}
    email = data.get("email", "").strip()
    password = data.get("password", "").strip()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, full_name, email, username, password
        FROM users
        WHERE email = ?
        """,
        (email,),
    )
    user = cursor.fetchone()
    conn.close()

    if user and check_password_hash(user[4], password):
        session["user_id"] = user[0]
        session["username"] = user[3]
        session["full_name"] = user[1]
        session["email"] = user[2]
        return jsonify({"success": True, "message": f"Welcome back, {user[1]}!"})

    return jsonify({"success": False, "message": "Invalid email or password."})


@app.route("/dashboard")
@login_required
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return (
        f"<h1 style='font-family:sans-serif;padding:40px'>"
        f"Welcome, {session.get('full_name', session.get('username', 'Traveler'))}! Dashboard coming soon."
        f"</h1>"
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/api/sos/contacts", methods=["GET"])
@login_required
def api_sos_contacts():
    user_profile = fetch_user_profile(session.get("user_id"))
    return jsonify({
        "contacts": get_sos_contacts(user_profile),
        "guardian": {
            "name": (user_profile or {}).get("guardian_name"),
            "phone": (user_profile or {}).get("guardian_phone"),
            "email": (user_profile or {}).get("guardian_email"),
        },
    })


@app.route("/api/safety-monitoring/status", methods=["GET"])
@login_required
def api_safety_monitoring_status():
    record = get_safety_monitoring_record(session.get("user_id"))
    return jsonify(build_safety_monitoring_payload(record))


@app.route("/api/safety-monitoring/activate", methods=["POST"])
@login_required
def api_safety_monitoring_activate():
    data = request.get_json(force=True) or {}
    user_id = session.get("user_id")
    now = utcnow()
    record = upsert_safety_monitoring_record(
        user_id,
        is_active=True,
        activated_at=isoformat_or_none(now),
        next_prompt_at=isoformat_or_none(now + timedelta(seconds=get_safety_prompt_interval())),
        prompt_started_at=None,
        response_deadline_at=None,
        awaiting_response=False,
        auto_sos_sent_at=None,
        stay_name=(data.get("stay_name") or "").strip() or None,
        destination=(data.get("destination") or "").strip() or None,
    )
    return jsonify({
        "success": True,
        "message": "Safety monitoring activated.",
        "monitoring": build_safety_monitoring_payload(record),
    })


@app.route("/api/safety-monitoring/location", methods=["POST"])
@login_required
def api_safety_monitoring_location():
    data = request.get_json(force=True) or {}
    user_id = session.get("user_id")
    lat = data.get("latitude")
    lng = data.get("longitude")
    accuracy = data.get("accuracy")

    if lat is None or lng is None:
        return jsonify({"success": False, "message": "Missing coordinates."}), 400

    record = upsert_safety_monitoring_record(
        user_id,
        last_known_latitude=lat,
        last_known_longitude=lng,
        last_known_accuracy=accuracy,
        last_location_at=isoformat_or_none(utcnow()),
    )
    return jsonify({
        "success": True,
        "monitoring": build_safety_monitoring_payload(record),
    })


@app.route("/api/safety-monitoring/prompt", methods=["POST"])
@login_required
def api_safety_monitoring_prompt():
    user_id = session.get("user_id")
    record = get_safety_monitoring_record(user_id)
    if not record or not record.get("is_active"):
        return jsonify({"success": False, "message": "Safety monitoring is not active."}), 400

    now = utcnow()
    next_prompt_at = parse_iso_datetime(record.get("next_prompt_at"))
    if next_prompt_at and now + timedelta(seconds=1) < next_prompt_at:
        return jsonify({
            "success": False,
            "message": "Prompt is not due yet.",
            "monitoring": build_safety_monitoring_payload(record),
        }), 409

    record = upsert_safety_monitoring_record(
        user_id,
        prompt_started_at=isoformat_or_none(now),
        response_deadline_at=isoformat_or_none(now + timedelta(seconds=get_safety_response_timeout())),
        awaiting_response=True,
    )
    return jsonify({
        "success": True,
        "message": "Safety check started.",
        "monitoring": build_safety_monitoring_payload(record),
    })


@app.route("/api/safety-monitoring/respond", methods=["POST"])
@login_required
def api_safety_monitoring_respond():
    user_id = session.get("user_id")
    record = get_safety_monitoring_record(user_id)
    if not record or not record.get("is_active"):
        return jsonify({"success": False, "message": "Safety monitoring is not active."}), 400

    now = utcnow()
    record = upsert_safety_monitoring_record(
        user_id,
        next_prompt_at=isoformat_or_none(now + timedelta(seconds=get_safety_prompt_interval())),
        prompt_started_at=None,
        response_deadline_at=None,
        awaiting_response=False,
        last_safe_at=isoformat_or_none(now),
        auto_sos_sent_at=None,
    )
    return jsonify({
        "success": True,
        "message": "Safety response recorded.",
        "monitoring": build_safety_monitoring_payload(record),
    })


@app.route("/api/safety-monitoring/timeout", methods=["POST"])
@login_required
def api_safety_monitoring_timeout():
    user_id = session.get("user_id")
    record = get_safety_monitoring_record(user_id)
    if not record or not record.get("is_active"):
        return jsonify({"success": False, "message": "Safety monitoring is not active."}), 400
    if not record.get("awaiting_response"):
        return jsonify({
            "success": False,
            "message": "No pending safety prompt.",
            "monitoring": build_safety_monitoring_payload(record),
        }), 409

    deadline = parse_iso_datetime(record.get("response_deadline_at"))
    now = utcnow()
    if deadline and now < deadline:
        return jsonify({
            "success": False,
            "message": "Response window is still open.",
            "monitoring": build_safety_monitoring_payload(record),
        }), 409

    user_profile = fetch_user_profile(user_id)
    result = dispatch_sos_alert(
        user_profile,
        lat=record.get("last_known_latitude"),
        lng=record.get("last_known_longitude"),
        accuracy=record.get("last_known_accuracy"),
        trigger_reason="automatic_timeout",
    )
    record = upsert_safety_monitoring_record(
        user_id,
        next_prompt_at=isoformat_or_none(now + timedelta(seconds=get_safety_prompt_interval())),
        prompt_started_at=None,
        response_deadline_at=None,
        awaiting_response=False,
        auto_sos_sent_at=isoformat_or_none(now),
    )
    result["monitoring"] = build_safety_monitoring_payload(record)
    return jsonify(result), (200 if result["success"] else 500)


@app.route("/api/sos/trigger", methods=["POST"])
@login_required
def api_sos_trigger():
    data = request.get_json(force=True) or {}
    lat = data.get("latitude")
    lng = data.get("longitude")
    accuracy = data.get("accuracy", "?")

    user_profile = fetch_user_profile(session.get("user_id"))
    if not user_profile:
        return jsonify({"success": False, "error": "User profile not found"}), 404
    result = dispatch_sos_alert(user_profile, lat=lat, lng=lng, accuracy=accuracy, trigger_reason="manual")
    if lat is not None and lng is not None:
        upsert_safety_monitoring_record(
            session.get("user_id"),
            last_known_latitude=lat,
            last_known_longitude=lng,
            last_known_accuracy=accuracy,
            last_location_at=isoformat_or_none(utcnow()),
        )
    return jsonify(result), (200 if result["success"] else 500)

# ✅ ✅ ONLY FIX APPLIED HERE
@app.route("/stay")
@login_required
def stay():
    destination = request.args.get("destination", request.args.get("dest", "kashmir")).lower().strip()
    return render_template("stay.html", destination=destination)

@app.route("/calculate-budget", methods=["POST"])
def calculate_budget():
    data = request.json
    people = int(data["people"])
    per_head = int(data["per_head"])
    total = people * per_head
    return jsonify({
        "people": people,
        "per_head": per_head,
        "total_budget": total,
        "stay_budget": round(total * 0.4),
        "travel_budget": round(total * 0.25),
        "food_budget": round(total * 0.35)
    })

@app.route("/get-routes", methods=["POST"])
def get_routes():
    data = request.json
    from_loc = data.get("from", "").strip()
    to_loc   = data.get("to", "").strip()

    route_key = f"{from_loc}-{to_loc}"
    base_routes = ROUTES_DB.get(route_key, GENERIC_ROUTES)

    routes = []
    for r in base_routes:
        route = dict(r)
        route["route"] = f"{from_loc} → {to_loc}"
        routes.append(route)

    return jsonify({"routes": routes, "count": len(routes)})

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
