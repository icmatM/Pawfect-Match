"""Database, demo data and business rules for Pawfect Match."""
import hashlib
import re
import secrets
import sqlite3
import time
from pathlib import Path

PETS = [
    ("Once", "Dog", "Collie mix", 24, "Female", "Once loves a long walk and a good game of fetch. She would thrive with an active family who enjoys the outdoors.", 0),
    ("Mango", "Cat", "Orange tabby", 5, "Male", "Mango is a playful kitten who likes to chase ribbons and nap in a sunny window. He needs a home with safe indoor space.", 1),
    ("Biscoff", "Dog", "Labrador mix", 15, "Male", "Biscoff greets every visitor with a wagging tail. He loves meeting people and would enjoy a family that can practice leash walking with him.", 2),
    ("Luna", "Cat", "Silver tabby", 36, "Female", "Luna is a gentle observer. Give her a quiet corner, a scratching post and a little patience, and she will curl up beside you.", 3),
    ("Twice", "Dog", "Maltese mix", 18, "Female", "Twice loves short walks and staying close to her humans. She needs regular brushing and would do well in a small home.", 4),
    ("Pepper", "Cat", "Tuxedo shorthair", 8, "Male", "Pepper is a curious climber and an expert at finding cozy boxes. He likes interactive toys and a perch by the window.", 5),
    ("Sunny", "Dog", "Aspin", 48, "Female", "Sunny enjoys neighborhood walks and relaxed afternoons. She warms up slowly and needs a patient adopter.", 6),
    ("Pippa", "Cat", "Calico", 30, "Female", "Pippa loves chin scratches and watching birds. She is happiest as the only pet in a calm indoor home.", 7),
    ("Bruno", "Dog", "Chocolate Labrador", 84, "Male", "Bruno is an easygoing senior who loves gentle walks and soft bedding. A home with few stairs would suit him well.", 8)
]
DEMO_USERS = [
    ("Alex Cruz", "alex@example.com", "adopter"),
    ("Shelter team", "staff@example.com", "staff")
]


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def connect(path):
    db = sqlite3.connect(path, timeout=8)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600000)
    return salt + "." + digest.hex()


def initialize(db):
    db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf8"))
    with db:
        if not db.execute("SELECT 1 FROM users").fetchone():
            db.executemany("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                           [(n, e, password_hash(secrets.token_urlsafe(32)), r) for n, e, r in DEMO_USERS])
            db.executemany("INSERT INTO pets(name,species,breed,months,sex,bio,photo) VALUES(?,?,?,?,?,?,?)", PETS)


def field(data, key, low=1, high=60, choices=None):
    value = data.get(key)
    if not isinstance(value, str):
        raise Problem("Missing " + key + ".")
    if key != "password":
        value = value.strip()
    if not low <= len(value) <= high or (choices and value not in choices):
        raise Problem("Check the " + key + " field.")
    return value


def number(data, key, low=1, high=2147483647):
    value = data.get(key)
    if type(value) is not int or not low <= value <= high:
        raise Problem("Invalid " + key + ".")
    return value


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(db, token):
    return db.execute("""SELECT u.id,u.name,u.email,u.role FROM users u JOIN sessions s
                         ON s.user_id=u.id WHERE s.token_hash=? AND expires>?""",
                      (token_hash(token), time.time())).fetchone()


def authenticate(db, data, register):
    email = field(data, "email", 5, 160).lower()
    password = field(data, "password", 8, 128)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise Problem("Enter a valid email address.")
    if register:
        name = field(data, "name", 2, 60)
        try:
            uid = db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'adopter')",
                             (name, email, password_hash(password))).lastrowid
        except sqlite3.IntegrityError:
            raise Problem("That email is already registered.", 409)
    else:
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not user or not secrets.compare_digest(user["password_hash"],
                password_hash(password, user["password_hash"].split(".")[0])):
            raise Problem("Incorrect email or password.", 401)
        uid = user["id"]
    return start_session(db, uid)


def demo_session(db, data):
    # Local classroom mode only. Only the two fixed sample profiles are selectable.
    role = field(data, "role", choices=["staff", "adopter"])
    email = next(email for _, email, r in DEMO_USERS if r == role)
    profile = db.execute("SELECT id FROM users WHERE email=? AND role=?", (email, role)).fetchone()
    if not profile:
        raise Problem("Sample profile unavailable.", 404)
    return start_session(db, profile["id"])


def start_session(db, uid):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
    db.execute("INSERT INTO sessions VALUES(?,?,?)", (token_hash(token), uid, int(time.time())+28800))
    return token


def state(db, user):
    staff = user and user["role"] == "staff"
    pets = db.execute("SELECT * FROM pets " + ("" if staff else "WHERE status='Available' ") + "ORDER BY id")
    result = dict(user=dict(user) if user else None, pets=list(map(dict, pets)), saved=[], applications=[])
    if user:
        result["saved"] = [r[0] for r in db.execute("SELECT pet_id FROM favorites WHERE user_id=?", (user["id"],))]
        query = """SELECT a.*,p.name AS pet,p.photo,u.name AS applicant,u.email
                   FROM applications a JOIN users u ON a.user_id=u.id JOIN pets p ON a.pet_id=p.id """
        if not staff:
            query += "WHERE a.user_id=? "
        query += "ORDER BY a.status='Pending' DESC, a.id DESC"
        result["applications"] = list(map(dict, db.execute(query, () if staff else (user["id"],))))
    return result


def available(db, pid):
    if not db.execute("SELECT 1 FROM pets WHERE id=? AND status='Available'", (pid,)).fetchone():
        raise Problem("This pet is no longer available.", 409)


def edit_pet(db, data):
    species = field(data, "species", choices=["Dog", "Cat"])
    photo = number(data, "photo", 0, 8)
    if PETS[photo][1] != species:
        raise Problem("Choose a matching photo.")
    values = (field(data, "name", 1, 36), species, field(data, "breed", 1, 42),
              number(data, "months", 1, 360), field(data, "sex", choices=["Male", "Female"]),
              field(data, "bio", 10, 500), photo)
    if data.get("id") is None:
        db.execute("INSERT INTO pets(name,species,breed,months,sex,bio,photo) VALUES(?,?,?,?,?,?,?)", values)
    else:
        pid = number(data, "id")
        available(db, pid)
        db.execute("UPDATE pets SET name=?,species=?,breed=?,months=?,sex=?,bio=?,photo=? WHERE id=?", values+(pid,))


def decide(db, user, data):
    aid = number(data, "id")
    row = db.execute("SELECT * FROM applications WHERE id=? AND status='Pending'", (aid,)).fetchone()
    if not row:
        raise Problem("Application is no longer pending.", 409)
    if user["role"] == "staff":
        status = field(data, "status", choices=["Approved", "Declined"])
        reviewer = user["id"]
    else:
        if row["user_id"] != user["id"] or data.get("status") != "Withdrawn":
            raise Problem("You can only withdraw your own request.", 403)
        status, reviewer = "Withdrawn", None
    pid = row["pet_id"]
    available(db, pid)
    db.execute("UPDATE applications SET status=?,reviewed_by=?,updated=CURRENT_TIMESTAMP WHERE id=?",
               (status, reviewer, aid))
    if status == "Approved":
        db.execute("UPDATE pets SET status='Adopted' WHERE id=?", (pid,))
        db.execute("""UPDATE applications SET status='Declined',reviewed_by=?,updated=CURRENT_TIMESTAMP
                      WHERE pet_id=? AND status='Pending'""", (reviewer, pid))
        db.execute("DELETE FROM favorites WHERE pet_id=?", (pid,))


def change(db, user, action, data):
    if not user:
        raise Problem("Please sign in again.", 401)
    if action == "decision":
        return decide(db, user, data)
    if action in ("pet", "archive", "restore"):
        if user["role"] != "staff":
            raise Problem("Shelter staff only.", 403)
        if action == "pet":
            return edit_pet(db, data)
        pid = number(data, "id")
        if action == "archive":
            available(db, pid)
            if db.execute("SELECT 1 FROM applications WHERE pet_id=? AND status='Pending'", (pid,)).fetchone():
                raise Problem("Review the pending applications first.", 409)
            db.execute("UPDATE pets SET status='Archived' WHERE id=?", (pid,))
        elif not db.execute("UPDATE pets SET status='Available' WHERE id=? AND status='Archived'", (pid,)).rowcount:
            raise Problem("Only archived listings can be restored.", 409)
    elif action in ("favorite", "apply"):
        if user["role"] != "adopter":
            raise Problem("Sign in as an adopter.", 403)
        pid = number(data, "id")
        available(db, pid)
        if action == "favorite":
            if type(data.get("save")) is not bool:
                raise Problem("Choose a save action.")
            sql = "INSERT OR IGNORE INTO favorites VALUES(?,?)" if data["save"] else "DELETE FROM favorites WHERE user_id=? AND pet_id=?"
            db.execute(sql, (user["id"], pid))
        else:
            home = field(data, "home", choices=["House", "Apartment", "Other"])
            message = field(data, "message", 10, 500)
            try:
                db.execute("INSERT INTO applications(user_id,pet_id,home,message) VALUES(?,?,?,?)",
                           (user["id"], pid, home, message))
            except sqlite3.IntegrityError:
                raise Problem("You already have a pending request for this pet.", 409)
    else:
        raise Problem("Unknown operation.", 404)
