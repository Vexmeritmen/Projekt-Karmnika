import os
import sqlite3
import uuid

import cv2


class ObservationDatabase:
    def __init__(self, db_path="observations/observations.db"):
        self.root = os.path.dirname(os.path.abspath(db_path))
        os.makedirs(self.root, exist_ok=True)

        self.connection = sqlite3.connect(db_path)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS observations ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "species TEXT, "
            "confidence REAL, "
            "top5 TEXT, "
            "observed_at TEXT, "
            "image_path TEXT, "
            "detections INTEGER)"
        )
        self.connection.commit()

    def add(self, species, confidence, top5, observed_at, photo, detections):
        day_folder = observed_at.strftime("%Y-%m-%d")
        file_name = observed_at.strftime("%H%M%S") + "_" + uuid.uuid4().hex[:6] + ".jpg"
        relative_path = "images/" + day_folder + "/" + file_name

        os.makedirs(os.path.join(self.root, "images", day_folder), exist_ok=True)
        saved, encoded = cv2.imencode(".jpg", photo, [cv2.IMWRITE_JPEG_QUALITY, 92])
        with open(os.path.join(self.root, relative_path), "wb") as f:
            f.write(encoded.tobytes())

        cursor = self.connection.execute(
            "INSERT INTO observations (species, confidence, top5, observed_at, image_path, detections) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (species, float(confidence), top5, observed_at.isoformat(timespec="seconds"), relative_path, detections),
        )
        self.connection.commit()
        return cursor.lastrowid

    def close(self):
        self.connection.close()
