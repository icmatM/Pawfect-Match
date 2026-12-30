PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('adopter','staff'))
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS pets (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    species TEXT NOT NULL CHECK(species IN ('Dog','Cat')),
    breed TEXT NOT NULL,
    months INTEGER NOT NULL CHECK(months BETWEEN 1 AND 360),
    sex TEXT NOT NULL CHECK(sex IN ('Female','Male')),
    bio TEXT NOT NULL,
    photo INTEGER NOT NULL CHECK(photo BETWEEN 0 AND 8),
    status TEXT NOT NULL DEFAULT 'Available' CHECK(status IN ('Available','Adopted','Archived'))
);
CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER REFERENCES users(id),
    pet_id INTEGER REFERENCES pets(id),
    PRIMARY KEY(user_id,pet_id)
);
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    pet_id INTEGER NOT NULL REFERENCES pets(id),
    home TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Approved','Declined','Withdrawn')),
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_by INTEGER REFERENCES users(id),
    updated TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS one_pending_request ON applications(user_id,pet_id) WHERE status='Pending';
CREATE UNIQUE INDEX IF NOT EXISTS one_adoption ON applications(pet_id) WHERE status='Approved';
CREATE INDEX IF NOT EXISTS by_pet ON applications(pet_id,status);
