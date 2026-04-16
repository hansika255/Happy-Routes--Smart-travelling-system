import os
import random
import sqlite3
import uuid
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Blueprint, Flask, jsonify, redirect, render_template, request, session, url_for
from flask_cors import CORS


guide_bp = Blueprint("guide_backend", __name__)
GUIDE_DB_PATH = None
BASE_DIR = Path(__file__).resolve().parent.parent

DESTINATION_OPTIONS = [
    "Kashmir",
    "Uttarakhand",
    "Himachal",
    "Goa",
    "Punjab",
    "Rajasthan",
    "Kerala",
    "Ladakh",
    "Meghalaya",
    "Sikkim",
]

DESTINATION_MAP = {
    "punjab": "Punjab",
    "kashmir": "Kashmir",
    "uttarakhand": "Uttarakhand",
    "rajasthan": "Rajasthan",
    "kerala": "Kerala",
    "himachal": "Himachal",
    "himachal pradesh": "Himachal",
    "goa": "Goa",
    "sikkim": "Sikkim",
    "meghalaya": "Meghalaya",
    "ladakh": "Ladakh",
}

SEEDED_GUIDES = [
    {
        "guide_code": "IIG-001",
        "full_name": "Ranjit Singh",
        "email": "ranjit.singh@mail.com",
        "phone": "+91 98140 22334",
        "base_city": "Amritsar, Punjab",
        "primary_destination": "Punjab",
        "supported_destinations": ["Punjab", "Rajasthan"],
        "languages": ["Hindi", "Punjabi", "English"],
        "specialties": ["Cultural Heritage", "Photography", "Village Tours"],
        "government_license": "PB-TG-2022-1134",
        "daily_rate": 4200,
        "max_group_size": 12,
        "bio": "Amritsar-based guide with deep roots in Sikh heritage and the food culture of Punjab.",
        "rating": 4.8,
        "completed_trips": 134,
        "verification_badge": "Government ID + Guide network verified",
        "access_code": "GUIDE123",
        "vehicle_type": "Local transport on request",
        "status": "approved",
        "is_seeded": 1,
    },
    {
        "guide_code": "IIG-002",
        "full_name": "Fatima Khan",
        "email": "fatima.k@mail.com",
        "phone": "+91 94190 55678",
        "base_city": "Srinagar, Kashmir",
        "primary_destination": "Kashmir",
        "supported_destinations": ["Kashmir", "Ladakh"],
        "languages": ["Kashmiri", "Hindi", "English", "Urdu"],
        "specialties": ["Photography", "Trekking", "Cultural Heritage"],
        "government_license": "JK-TG-2021-0887",
        "daily_rate": 5500,
        "max_group_size": 8,
        "bio": "Kashmir-born guide passionate about the valleys, houseboats, and ancient shrines of the north.",
        "rating": 4.9,
        "completed_trips": 98,
        "verification_badge": "High-altitude trained + Verified",
        "access_code": "GUIDE123",
        "vehicle_type": "SUV + trekking support",
        "status": "approved",
        "is_seeded": 1,
    },
    {
        "guide_code": "IIG-003",
        "full_name": "Ananya Krishnan",
        "email": "ananya.k@mail.com",
        "phone": "+91 94470 88901",
        "base_city": "Thiruvananthapuram, Kerala",
        "primary_destination": "Kerala",
        "supported_destinations": ["Kerala", "Goa"],
        "languages": ["Malayalam", "English", "Hindi", "German"],
        "specialties": ["Wellness & Yoga", "Water Sports", "Culinary Tours", "Wildlife & Nature"],
        "government_license": "KL-TG-2023-0562",
        "daily_rate": 3800,
        "max_group_size": 10,
        "bio": "Kerala native and yoga instructor who blends Ayurveda, backwater cruises and coastal culture into unforgettable journeys.",
        "rating": 4.7,
        "completed_trips": 76,
        "verification_badge": "Wellness guide + Verified",
        "access_code": "GUIDE123",
        "vehicle_type": "Houseboat and taxi partners",
        "status": "approved",
        "is_seeded": 1,
    },
    {
        "guide_code": "IIG-004",
        "full_name": "Tenzin Wangchuk",
        "email": "tenzin.w@mail.com",
        "phone": "+91 96190 34520",
        "base_city": "Gangtok, Sikkim",
        "primary_destination": "Sikkim",
        "supported_destinations": ["Sikkim", "Meghalaya", "Uttarakhand"],
        "languages": ["Nepali", "Hindi", "English"],
        "specialties": ["Trekking", "Photography", "Adventure Sports", "Cultural Heritage"],
        "government_license": "SK-TG-2020-0441",
        "daily_rate": 4800,
        "max_group_size": 8,
        "bio": "Himalayan expert guiding since 2010. Khangchendzonga expeditions and living root bridges of Meghalaya are core specialties.",
        "rating": 4.8,
        "completed_trips": 182,
        "verification_badge": "Mountain specialist + Verified",
        "access_code": "GUIDE123",
        "vehicle_type": "Trek logistics and local cab support",
        "status": "approved",
        "is_seeded": 1,
    },
]


def _ensure_guide_schema(cursor):
    cursor.execute("PRAGMA table_info(tour_guides)")
    existing_columns = {row[1] for row in cursor.fetchall()}

    required_columns = {
        "destination": "TEXT NOT NULL DEFAULT 'Kashmir'",
        "guide_code": "TEXT",
        "primary_destination": "TEXT NOT NULL DEFAULT 'Kashmir'",
        "supported_destinations": "TEXT NOT NULL DEFAULT 'Kashmir'",
        "government_license": "TEXT NOT NULL DEFAULT ''",
        "daily_rate": "INTEGER NOT NULL DEFAULT 0",
        "hourly_rate": "INTEGER NOT NULL DEFAULT 0",
        "max_group_size": "INTEGER NOT NULL DEFAULT 1",
        "bio": "TEXT",
        "guide_status": "TEXT NOT NULL DEFAULT 'approved'",
        "is_seeded": "INTEGER NOT NULL DEFAULT 0",
    }

    for column_name, column_sql in required_columns.items():
        if column_name not in existing_columns:
            cursor.execute(f"ALTER TABLE tour_guides ADD COLUMN {column_name} {column_sql}")


def _backfill_existing_guides(cursor):
    cursor.execute(
        """
        SELECT id, email, full_name, base_city, destination, languages, specialties,
               vehicle_type, hourly_rate, rating, completed_trips, verification_badge,
               access_code, guide_code, primary_destination, supported_destinations,
               government_license, daily_rate, max_group_size, bio, guide_status, is_seeded
        FROM tour_guides
        """
    )
    rows = cursor.fetchall()

    seeded_by_email = {guide["email"]: guide for guide in SEEDED_GUIDES}
    for row in rows:
        guide_id = row[0]
        email = row[1]
        full_name = row[2] or "Guide"
        base_city = row[3] or "Unknown"
        legacy_destination = normalize_destination_name(row[4] or "Kashmir")
        languages = row[5] or "Hindi, English"
        specialties = row[6] or "Local tours"
        vehicle_type = row[7] or "Local transport on request"
        hourly_rate = row[8] or 0
        verification_badge = row[11] or "Verified guide"
        access_code = row[12] or "GUIDE123"
        guide_code = row[13]
        primary_destination = row[14]
        supported_destinations = row[15]
        government_license = row[16]
        daily_rate = row[17]
        max_group_size = row[18]
        bio = row[19]
        guide_status = row[20]
        is_seeded = row[21]

        seeded = seeded_by_email.get(email)
        fallback_code = seeded["guide_code"] if seeded else f"IIG-{guide_id:03d}"
        fallback_primary_destination = seeded["primary_destination"] if seeded else legacy_destination
        fallback_supported_destinations = ",".join(seeded["supported_destinations"]) if seeded else legacy_destination
        fallback_license = seeded["government_license"] if seeded else f"LEGACY-{guide_id:04d}"
        fallback_daily_rate = seeded["daily_rate"] if seeded else (hourly_rate or 0)
        fallback_group_size = seeded["max_group_size"] if seeded else 10
        fallback_bio = seeded["bio"] if seeded else f"{full_name} is available for {legacy_destination} trips."
        fallback_status = seeded["status"] if seeded else "approved"
        fallback_seeded = seeded["is_seeded"] if seeded else 0

        needs_update = any([
            not guide_code,
            not primary_destination,
            not supported_destinations,
            not government_license,
            not daily_rate,
            not hourly_rate,
            not max_group_size,
            not bio,
            not guide_status,
            is_seeded is None,
            not verification_badge,
            not access_code,
            not vehicle_type,
            not languages,
            not specialties,
            not base_city,
            not full_name,
        ])

        if not needs_update:
            continue

        cursor.execute(
            """
            UPDATE tour_guides
            SET guide_code = COALESCE(guide_code, ?),
                primary_destination = COALESCE(NULLIF(primary_destination, ''), ?),
                supported_destinations = COALESCE(NULLIF(supported_destinations, ''), ?),
                government_license = COALESCE(NULLIF(government_license, ''), ?),
                daily_rate = CASE WHEN daily_rate IS NULL OR daily_rate = 0 THEN ? ELSE daily_rate END,
                hourly_rate = CASE WHEN hourly_rate IS NULL OR hourly_rate = 0 THEN ? ELSE hourly_rate END,
                max_group_size = CASE WHEN max_group_size IS NULL OR max_group_size = 0 THEN ? ELSE max_group_size END,
                bio = COALESCE(NULLIF(bio, ''), ?),
                guide_status = COALESCE(NULLIF(guide_status, ''), ?),
                is_seeded = CASE WHEN is_seeded IS NULL THEN ? ELSE is_seeded END,
                verification_badge = COALESCE(NULLIF(verification_badge, ''), ?),
                access_code = COALESCE(NULLIF(access_code, ''), ?),
                vehicle_type = COALESCE(NULLIF(vehicle_type, ''), ?),
                languages = COALESCE(NULLIF(languages, ''), ?),
                specialties = COALESCE(NULLIF(specialties, ''), ?),
                base_city = COALESCE(NULLIF(base_city, ''), ?),
                full_name = COALESCE(NULLIF(full_name, ''), ?)
            WHERE id = ?
            """,
            (
                fallback_code,
                fallback_primary_destination,
                fallback_supported_destinations,
                fallback_license,
                fallback_daily_rate,
                fallback_daily_rate,
                fallback_group_size,
                fallback_bio,
                fallback_status,
                fallback_seeded,
                verification_badge,
                access_code,
                vehicle_type,
                languages,
                specialties,
                base_city,
                full_name,
                guide_id,
            ),
        )


def init_guide_backend(db_path):
    global GUIDE_DB_PATH
    GUIDE_DB_PATH = Path(db_path)

    conn = sqlite3.connect(GUIDE_DB_PATH, timeout=30)
    cursor = conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout = 30000")
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS tour_guides (
            id                     INTEGER PRIMARY KEY AUTOINCREMENT,
            guide_code             TEXT UNIQUE NOT NULL,
            full_name              TEXT NOT NULL,
            email                  TEXT UNIQUE NOT NULL,
            phone                  TEXT NOT NULL,
            base_city              TEXT NOT NULL,
            destination            TEXT NOT NULL,
            primary_destination    TEXT NOT NULL,
            supported_destinations TEXT NOT NULL,
            languages              TEXT NOT NULL,
            specialties            TEXT NOT NULL,
            government_license     TEXT NOT NULL,
            daily_rate             INTEGER NOT NULL,
            hourly_rate            INTEGER NOT NULL,
            max_group_size         INTEGER NOT NULL,
            bio                    TEXT,
            rating                 REAL NOT NULL DEFAULT 4.6,
            completed_trips        INTEGER NOT NULL DEFAULT 0,
            verification_badge     TEXT NOT NULL,
            access_code            TEXT NOT NULL,
            vehicle_type           TEXT NOT NULL,
            guide_status           TEXT NOT NULL DEFAULT 'approved',
            is_seeded              INTEGER NOT NULL DEFAULT 0,
            is_active              INTEGER NOT NULL DEFAULT 1,
            created_at             TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS guide_bookings (
            id                    INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_code          TEXT UNIQUE NOT NULL,
            traveler_id           INTEGER NOT NULL,
            traveler_name         TEXT NOT NULL,
            traveler_email        TEXT NOT NULL,
            traveler_phone        TEXT,
            destination           TEXT NOT NULL,
            guide_id              INTEGER NOT NULL,
            trip_date             TEXT NOT NULL,
            start_time            TEXT NOT NULL,
            pickup_point          TEXT NOT NULL,
            group_size            INTEGER NOT NULL,
            notes                 TEXT,
            safety_acknowledged   INTEGER NOT NULL DEFAULT 0,
            status                TEXT NOT NULL DEFAULT 'pending',
            accepted_at           TEXT,
            created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (traveler_id) REFERENCES users (id),
            FOREIGN KEY (guide_id) REFERENCES tour_guides (id)
        )
        """
    )
    try:
        _ensure_guide_schema(cursor)
        _backfill_existing_guides(cursor)

        for guide in SEEDED_GUIDES:
            cursor.execute(
                """
                INSERT OR IGNORE INTO tour_guides
                (guide_code, full_name, email, phone, base_city, destination, primary_destination,
                 supported_destinations, languages, specialties, government_license,
                 daily_rate, hourly_rate, max_group_size, bio, rating, completed_trips,
                 verification_badge, access_code, vehicle_type, guide_status, is_seeded, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    guide["guide_code"],
                    guide["full_name"],
                    guide["email"],
                    guide["phone"],
                    guide["base_city"],
                    guide["primary_destination"],
                    guide["primary_destination"],
                    ",".join(guide["supported_destinations"]),
                    ", ".join(guide["languages"]),
                    ", ".join(guide["specialties"]),
                    guide["government_license"],
                    guide["daily_rate"],
                    guide["daily_rate"],
                    guide["max_group_size"],
                    guide["bio"],
                    guide["rating"],
                    guide["completed_trips"],
                    guide["verification_badge"],
                    guide["access_code"],
                    guide["vehicle_type"],
                    guide["status"],
                    guide["is_seeded"],
                    1,
                ),
            )

        conn.commit()
    except sqlite3.OperationalError as exc:
        conn.rollback()
        if "locked" not in str(exc).lower():
            conn.close()
            raise
    finally:
        conn.close()


def _connect():
    conn = sqlite3.connect(GUIDE_DB_PATH, timeout=30)
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def normalize_destination_name(value):
    cleaned = (value or "").strip().lower().replace("  ", " ")
    return DESTINATION_MAP.get(cleaned, (value or "Kashmir").strip().title())


def _destinations_to_csv(destinations):
    names = [normalize_destination_name(item) for item in destinations if str(item).strip()]
    unique = []
    for item in names:
        if item not in unique:
            unique.append(item)
    return ",".join(unique)


def _csv_to_destinations(value):
    return [item.strip() for item in (value or "").split(",") if item.strip()]


def fetch_user_profile(user_id):
    if not user_id:
        return None

    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, full_name, email, username, phone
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
    }


def _row_to_guide(row):
    destinations = _csv_to_destinations(row[6])
    return {
        "id": row[0],
        "guide_code": row[1],
        "full_name": row[2],
        "email": row[3],
        "phone": row[4],
        "base_city": row[5],
        "destination": row[6] and destinations[0] or row[5],
        "supported_destinations": destinations,
        "destination_summary": ", ".join(destinations),
        "languages": row[7],
        "specialties": row[8],
        "government_license": row[9],
        "daily_rate": row[10],
        "hourly_rate": row[11],
        "max_group_size": row[12],
        "bio": row[13],
        "rating": row[14],
        "completed_trips": row[15],
        "verification_badge": row[16],
        "access_code": row[17],
        "vehicle_type": row[18],
        "guide_status": row[19],
        "is_seeded": bool(row[20]),
    }


def fetch_guides(destination=None):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, guide_code, full_name, email, phone, base_city, supported_destinations,
               languages, specialties, government_license, daily_rate, hourly_rate,
               max_group_size, bio, rating, completed_trips, verification_badge,
               access_code, vehicle_type, guide_status, is_seeded
        FROM tour_guides
        WHERE is_active = 1
        ORDER BY is_seeded DESC, rating DESC, completed_trips DESC, full_name ASC
        """
    )
    guides = [_row_to_guide(row) for row in cursor.fetchall()]
    conn.close()

    selected_destination = normalize_destination_name(destination) if destination else None
    if selected_destination:
        guides = [
            guide for guide in guides
            if selected_destination in guide["supported_destinations"]
        ]

    return guides


def fetch_guide_account(email):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, guide_code, full_name, email, phone, base_city, supported_destinations,
               languages, specialties, government_license, daily_rate, hourly_rate,
               max_group_size, bio, rating, completed_trips, verification_badge,
               access_code, vehicle_type, guide_status, is_seeded
        FROM tour_guides
        WHERE email = ? AND is_active = 1
        """,
        (email,),
    )
    row = cursor.fetchone()
    conn.close()
    return _row_to_guide(row) if row else None


def generate_unique_guide_code():
    conn = _connect()
    cursor = conn.cursor()
    while True:
        guide_code = f"IIG-{random.randint(100, 999)}"
        cursor.execute("SELECT 1 FROM tour_guides WHERE guide_code = ?", (guide_code,))
        if not cursor.fetchone():
            conn.close()
            return guide_code


def fetch_guide_requests(guide_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, booking_code, traveler_name, traveler_email, traveler_phone,
               destination, trip_date, start_time, pickup_point, group_size,
               notes, safety_acknowledged, status, accepted_at, created_at
        FROM guide_bookings
        WHERE guide_id = ?
        ORDER BY
            CASE status WHEN 'pending' THEN 0 WHEN 'accepted' THEN 1 ELSE 2 END,
            created_at DESC
        """,
        (guide_id,),
    )
    rows = cursor.fetchall()
    conn.close()

    requests = []
    for row in rows:
        requests.append({
            "id": row[0],
            "booking_code": row[1],
            "traveler_name": row[2],
            "traveler_email": row[3],
            "traveler_phone": row[4],
            "destination": row[5],
            "trip_date": row[6],
            "start_time": row[7],
            "pickup_point": row[8],
            "group_size": row[9],
            "notes": row[10],
            "safety_acknowledged": bool(row[11]),
            "status": row[12],
            "accepted_at": row[13],
            "created_at": row[14],
        })
    return requests


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


def guide_login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("guide_email"):
            return redirect(url_for("guide_backend.guide_login"))
        return view_func(*args, **kwargs)

    return wrapped


@guide_bp.route("/guide-register")
def guide_register():
    return render_template("guide_register.html", destination_options=DESTINATION_OPTIONS)


@guide_bp.route("/api/guides/register", methods=["POST"])
def api_register_guide():
    data = request.get_json(force=True) or {}
    first_name = (data.get("first_name") or "").strip()
    last_name = (data.get("last_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    city = (data.get("city") or "").strip()
    bio = (data.get("bio") or "").strip()
    government_license = (data.get("government_license") or "").strip()
    destinations = data.get("destinations") or []
    languages = data.get("languages") or []
    specialties = data.get("specialties") or []

    try:
        experience = int(data.get("experience", 0))
        daily_rate = int(data.get("daily_rate", 0))
        max_group_size = int(data.get("max_group_size", 0))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Experience, rate, and max group size must be valid numbers."}), 400

    if not all([first_name, last_name, email, phone, city, government_license]):
        return jsonify({"success": False, "message": "Please complete all required guide fields."}), 400
    if not destinations:
        return jsonify({"success": False, "message": "Please choose at least one destination."}), 400
    if not languages:
        return jsonify({"success": False, "message": "Please choose at least one language."}), 400
    if not specialties:
        return jsonify({"success": False, "message": "Please choose at least one specialization."}), 400
    if daily_rate <= 0 or max_group_size <= 0:
        return jsonify({"success": False, "message": "Daily rate and max group size must be greater than zero."}), 400

    full_name = f"{first_name} {last_name}".strip()
    normalized_destinations = [normalize_destination_name(item) for item in destinations]
    if fetch_guide_account(email):
        return jsonify({"success": False, "message": "A guide profile with this email already exists."}), 400

    guide_code = generate_unique_guide_code()
    access_code = uuid.uuid4().hex[:8].upper()

    try:
        conn = _connect()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO tour_guides
            (guide_code, full_name, email, phone, base_city, destination, primary_destination,
             supported_destinations, languages, specialties, government_license,
             daily_rate, hourly_rate, max_group_size, bio, rating, completed_trips,
             verification_badge, access_code, vehicle_type, guide_status, is_seeded, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                guide_code,
                full_name,
                email,
                phone,
                city,
                normalized_destinations[0],
                normalized_destinations[0],
                _destinations_to_csv(normalized_destinations),
                ", ".join(languages),
                ", ".join(specialties),
                government_license,
                daily_rate,
                daily_rate,
                max_group_size,
                bio,
                4.6,
                0,
                "Newly onboarded guide",
                access_code,
                "Custom local transport",
                "approved",
                0,
                1,
            ),
        )
        conn.commit()
        conn.close()
    except sqlite3.IntegrityError as exc:
        error_text = str(exc).lower()
        if "email" in error_text:
            return jsonify({"success": False, "message": "A guide profile with this email already exists."}), 400
        if "guide_code" in error_text:
            return jsonify({"success": False, "message": "Guide code conflict. Please submit again."}), 400
        return jsonify({"success": False, "message": f"Guide registration failed: {exc}"}), 400

    return jsonify({
        "success": True,
        "message": "Guide profile created successfully.",
        "guide_code": guide_code,
        "access_code": access_code,
    })


@guide_bp.route("/guide-booking")
@login_required
def guide_booking():
    destination = normalize_destination_name(request.args.get("destination", "Kashmir"))
    user_profile = fetch_user_profile(session.get("user_id"))
    return render_template(
        "guide_booking.html",
        destination=destination,
        destination_options=DESTINATION_OPTIONS,
        guides=fetch_guides(destination),
        user_profile=user_profile,
    )


@guide_bp.route("/api/guide-bookings", methods=["POST"])
@login_required
def api_create_guide_booking():
    data = request.get_json(force=True) or {}
    user_profile = fetch_user_profile(session.get("user_id"))
    if not user_profile:
        return jsonify({"success": False, "message": "Traveler profile not found."}), 404

    try:
        guide_id = int(data.get("guide_id"))
        group_size = int(data.get("group_size", 1))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Guide and group size must be valid."}), 400

    destination = normalize_destination_name(data.get("destination") or "")
    trip_date = (data.get("trip_date") or "").strip()
    start_time = (data.get("start_time") or "").strip()
    pickup_point = (data.get("pickup_point") or "").strip()
    notes = (data.get("notes") or "").strip()
    safety_acknowledged = bool(data.get("safety_acknowledged"))

    if not all([destination, trip_date, start_time, pickup_point]):
        return jsonify({"success": False, "message": "Please complete all required booking fields."}), 400
    if not safety_acknowledged:
        return jsonify({"success": False, "message": "Please confirm the safety checklist before booking."}), 400

    selected_guide = next((guide for guide in fetch_guides(destination) if guide["id"] == guide_id), None)
    if not selected_guide:
        return jsonify({"success": False, "message": "Selected guide is not available for this destination."}), 404

    booking_code = f"GR-{uuid.uuid4().hex[:8].upper()}"
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO guide_bookings
        (booking_code, traveler_id, traveler_name, traveler_email, traveler_phone,
         destination, guide_id, trip_date, start_time, pickup_point, group_size,
         notes, safety_acknowledged)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            booking_code,
            user_profile["id"],
            user_profile["full_name"],
            user_profile["email"],
            user_profile["phone"],
            destination,
            guide_id,
            trip_date,
            start_time,
            pickup_point,
            group_size,
            notes,
            1 if safety_acknowledged else 0,
        ),
    )
    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": f"Request sent to {selected_guide['full_name']}. Waiting for guide acceptance.",
        "booking_code": booking_code,
    })


@guide_bp.route("/guide-login", methods=["GET", "POST"])
def guide_login():
    if request.method == "GET":
        return render_template("guide_login.html", demo_guides=fetch_guides())

    data = request.get_json(force=True) or {}
    email = (data.get("email") or "").strip().lower()
    access_code = (data.get("access_code") or "").strip()
    guide = fetch_guide_account(email)

    if not guide or guide["access_code"] != access_code:
        return jsonify({"success": False, "message": "Invalid guide email or access code."}), 401

    session["guide_id"] = guide["id"]
    session["guide_email"] = guide["email"]
    session["guide_name"] = guide["full_name"]
    return jsonify({"success": True, "message": f"Welcome, {guide['full_name']}!"})


@guide_bp.route("/guide-dashboard")
@guide_login_required
def guide_dashboard():
    guide = fetch_guide_account(session.get("guide_email", ""))
    if not guide:
        session.pop("guide_id", None)
        session.pop("guide_email", None)
        session.pop("guide_name", None)
        return redirect(url_for("guide_backend.guide_login"))

    return render_template(
        "guide_dashboard.html",
        guide=guide,
        requests_for_guide=fetch_guide_requests(guide["id"]),
    )


@guide_bp.route("/api/guide-dashboard/requests/<int:booking_id>/accept", methods=["POST"])
@guide_login_required
def api_accept_guide_request(booking_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE guide_bookings
        SET status = 'accepted',
            accepted_at = ?
        WHERE id = ? AND guide_id = ? AND status = 'pending'
        """,
        (datetime.now().isoformat(timespec="seconds"), booking_id, session.get("guide_id")),
    )
    conn.commit()
    changed = cursor.rowcount
    conn.close()

    if not changed:
        return jsonify({"success": False, "message": "This request is no longer available."}), 400

    return jsonify({"success": True, "message": "Booking accepted successfully."})


@guide_bp.route("/guide-logout")
def guide_logout():
    session.pop("guide_id", None)
    session.pop("guide_email", None)
    session.pop("guide_name", None)
    return redirect(url_for("guide_backend.guide_login"))


def create_guide_app():
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    CORS(app)
    app.secret_key = os.environ.get("HAPPY_ROUTES_SECRET_KEY", "happy-routes-dev-secret")
    app.register_blueprint(guide_bp)
    init_guide_backend(BASE_DIR / "happy_routes.db")

    @app.route("/")
    def guide_root():
        if session.get("guide_email"):
            return redirect(url_for("guide_backend.guide_dashboard"))
        return redirect(url_for("guide_backend.guide_login"))

    return app


if __name__ == "__main__":
    standalone_app = create_guide_app()
    standalone_app.run(host="0.0.0.0", port=5001, debug=True)
