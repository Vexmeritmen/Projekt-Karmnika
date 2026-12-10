import csv
import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timedelta

FOODS = [
    ("slonecznik", "Słonecznik", 1000, 1000, 200),
    ("proso", "Proso", 800, 800, 150),
    ("kule", "Kule tłuszczowe", 600, 600, 150),
    ("orzechy", "Orzechy", 500, 500, 100),
    ("owoce", "Suszone owoce", 800, 800, 150),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS foods (
    id TEXT PRIMARY KEY,
    name TEXT,
    level REAL,
    capacity REAL,
    min_level REAL
);
CREATE TABLE IF NOT EXISTS species_food (
    latin TEXT PRIMARY KEY,
    food_id TEXT,
    portion REAL
);
CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY,
    cooldown_minutes REAL,
    min_confidence REAL,
    last_camera_id INTEGER
);
CREATE TABLE IF NOT EXISTS visits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT,
    camera_id INTEGER,
    observed_at TEXT,
    bird_detected INTEGER,
    latin TEXT,
    confidence REAL,
    top5 TEXT,
    image_path TEXT,
    frames INTEGER,
    dispensed INTEGER,
    food_id TEXT,
    grams REAL,
    reason TEXT,
    corrected_to TEXT
);
"""


class SimulatedDispenser:
    def dispense(self, food_id, grams):
        print("Podajnik: wydaję " + str(grams) + " g, karma: " + food_id, flush=True)


class Feeder:
    def __init__(self, db_path, food_csv):
        self.lock = threading.Lock()
        self.dispenser = SimulatedDispenser()

        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

        if len(self.query("SELECT * FROM foods")) == 0:
            self.fill(food_csv)

    def query(self, sql, params=()):
        with self.lock:
            rows = self.db.execute(sql, params).fetchall()
            self.db.commit()

        result = []
        for row in rows:
            result.append(dict(row))
        return result

    def insert(self, sql, params):
        with self.lock:
            cursor = self.db.execute(sql, params)
            self.db.commit()
        return cursor.lastrowid

    def fill(self, food_csv):
        self.db.executemany("INSERT INTO foods VALUES (?, ?, ?, ?, ?)", FOODS)
        self.db.execute("INSERT INTO settings VALUES (1, 5, 0.6, NULL)")

        food_ids = {}
        for food in FOODS:
            food_ids[food[1]] = food[0]

        species = []
        with open(food_csv, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                species.append((row["latin_name"], food_ids[row["karma"]], 10))

        self.db.executemany("INSERT INTO species_food VALUES (?, ?, ?)", species)
        self.db.commit()

    def settings(self):
        return self.query("SELECT cooldown_minutes, min_confidence FROM settings WHERE id = 1")[0]

    def update_settings(self, cooldown_minutes, min_confidence):
        self.query("UPDATE settings SET cooldown_minutes = ?, min_confidence = ? WHERE id = 1",
                   (cooldown_minutes, min_confidence))
        return self.settings()

    def last_camera_id(self):
        return self.query("SELECT last_camera_id FROM settings WHERE id = 1")[0]["last_camera_id"]

    def set_last_camera_id(self, camera_id):
        self.query("UPDATE settings SET last_camera_id = ? WHERE id = 1", (camera_id,))

    def foods(self):
        return self.query("SELECT * FROM foods ORDER BY rowid")

    def food(self, food_id):
        return self.query("SELECT * FROM foods WHERE id = ?", (food_id,))[0]

    def set_food_level(self, food_id, level):
        self.query("UPDATE foods SET level = ? WHERE id = ?", (level, food_id))
        return self.food(food_id)

    def take_food(self, food_id, grams):
        self.dispenser.dispense(food_id, grams)
        self.query("UPDATE foods SET level = level - ? WHERE id = ?", (grams, food_id))

    def manual_dispense(self, food_id, grams):
        self.take_food(food_id, grams)
        return self.food(food_id)

    def assignments(self):
        result = {}
        for row in self.query("SELECT * FROM species_food"):
            result[row["latin"]] = row
        return result

    def update_assignment(self, latin, food_id, portion):
        self.query("INSERT OR REPLACE INTO species_food VALUES (?, ?, ?)", (latin, food_id, portion))
        return self.assignments()[latin]

    def decide(self, bird_detected, latin, confidence, when):
        settings = self.settings()
        min_confidence = settings["min_confidence"]
        cooldown_minutes = settings["cooldown_minutes"]

        if bird_detected == False:
            answer = {}
            answer["dispensed"] = False
            answer["reason"] = "Nie wykryto ptaka, karma nie została wydana."
            return answer

        if confidence < min_confidence:
            confidence_percent = round(confidence * 100)
            min_confidence_percent = round(min_confidence * 100)
            answer = {}
            answer["dispensed"] = False
            answer["reason"] = ("Za niska pewność (" + str(confidence_percent) + "% < "
                                + str(min_confidence_percent) + "%), karma nie została wydana.")
            return answer

        rows = self.query("SELECT * FROM species_food WHERE latin = ?", (latin,))
        if len(rows) == 0 or rows[0]["food_id"] is None:
            answer = {}
            answer["dispensed"] = False
            answer["reason"] = "Ten gatunek nie ma przypisanej karmy."
            return answer

        food_id = rows[0]["food_id"]
        portion = rows[0]["portion"]

        visit_time = datetime.fromisoformat(when)
        start_time = visit_time - timedelta(minutes=cooldown_minutes)
        start_text = start_time.isoformat(timespec="seconds")

        sql = ("SELECT observed_at FROM visits "
               "WHERE latin = ? AND dispensed = 1 AND observed_at > ? AND observed_at <= ? "
               "ORDER BY observed_at DESC LIMIT 1")
        last_feeding = self.query(sql, (latin, start_text, when))

        if len(last_feeding) > 0:
            last_time_text = last_feeding[0]["observed_at"][11:16]
            answer = {}
            answer["dispensed"] = False
            answer["food_id"] = food_id
            answer["reason"] = ("Limit: ten gatunek dostał karmę o " + last_time_text
                                + ", czyli mniej niż " + format(cooldown_minutes, "g") + " min temu.")
            return answer

        food = self.food(food_id)
        food_name = food["name"]
        food_level = food["level"]

        if food_level < portion:
            answer = {}
            answer["dispensed"] = False
            answer["food_id"] = food_id
            answer["reason"] = "Brak karmy: " + food_name + "."
            return answer

        answer = {}
        answer["dispensed"] = True
        answer["food_id"] = food_id
        answer["grams"] = portion
        answer["reason"] = "Wydano " + format(portion, "g") + " g karmy: " + food_name + "."
        return answer

    def add_visit(self, source, when, bird_detected, latin, confidence, top5, image_path=None, frames=None,
                  camera_id=None, allow_dispense=True):
        if allow_dispense:
            decision = self.decide(bird_detected, latin, confidence, when)
        else:
            decision = {}
            decision["dispensed"] = False
            decision["reason"] = "Wizyta sprzed uruchomienia karmnika, karma nie była wydawana."

        visit_id = self.insert(
            "INSERT INTO visits (source, camera_id, observed_at, bird_detected, latin, confidence, top5, "
            "image_path, frames, dispensed, food_id, grams, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (source, camera_id, when, bird_detected, latin, confidence, json.dumps(top5), image_path, frames,
             decision["dispensed"], decision.get("food_id"), decision.get("grams"), decision["reason"]),
        )

        if decision["dispensed"]:
            self.take_food(decision["food_id"], decision["grams"])

        return self.visit(visit_id)

    def visit(self, visit_id):
        return self.query("SELECT * FROM visits WHERE id = ?", (visit_id,))[0]

    def visits(self, limit, after_id, source):
        if source is None:
            return self.query("SELECT * FROM visits WHERE id > ? ORDER BY observed_at DESC, id DESC LIMIT ?",
                              (after_id, limit))
        return self.query("SELECT * FROM visits WHERE id > ? AND source = ? ORDER BY observed_at DESC, id DESC LIMIT ?",
                          (after_id, source, limit))

    def correct(self, visit_id, latin):
        self.query("UPDATE visits SET corrected_to = ? WHERE id = ?", (latin, visit_id))
        return self.visit(visit_id)


def parse_top5(text):
    result = []
    for part in text.split("; "):
        name, probability = part.rsplit(" ", 1)
        result.append((name, float(probability)))
    return result


class CameraSync:
    def __init__(self, feeder, observations_db):
        self.feeder = feeder
        self.observations_db = observations_db

    def read_new(self, after_id):
        if not os.path.exists(self.observations_db):
            return []

        connection = sqlite3.connect(self.observations_db, timeout=5)
        connection.row_factory = sqlite3.Row
        rows = connection.execute("SELECT * FROM observations WHERE id > ? ORDER BY id", (after_id,)).fetchall()
        connection.close()

        result = []
        for row in rows:
            result.append(dict(row))
        return result

    def sync_once(self):
        last_id = self.feeder.last_camera_id()

        if last_id is None:
            first_run = True
            last_id = 0
        else:
            first_run = False

        rows = self.read_new(last_id)

        for row in rows:
            top5 = parse_top5(row["top5"])

            if first_run == True:
                can_feed = False
            else:
                can_feed = True

            self.feeder.add_visit(
                "kamera",
                row["observed_at"],
                True,
                row["species"],
                row["confidence"],
                top5,
                image_path=row["image_path"],
                frames=row["detections"],
                camera_id=row["id"],
                allow_dispense=can_feed,
            )

            self.feeder.set_last_camera_id(row["id"])

        if first_run == True and len(rows) == 0:
            self.feeder.set_last_camera_id(0)

        number_of_visits = len(rows)

        if number_of_visits > 0 and first_run == False:
            print("Kamera: " + str(number_of_visits) + " nowych wizyt", flush=True)

        return number_of_visits

    def loop(self):
        while True:
            self.sync_once()
            time.sleep(2)

    def start(self):
        thread = threading.Thread(target=self.loop, daemon=True)
        thread.start()
