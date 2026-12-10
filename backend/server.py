import csv
import json
import os
import sys
import time
import uuid
from datetime import datetime
from typing import Optional

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

HERE = os.path.dirname(os.path.abspath(__file__))

MODEL_CODE_DIR = os.environ.get("MODEL_CODE_DIR", os.path.join(HERE, "..", "monitor"))
RUN_DIR = os.environ.get("RUN_DIR", os.path.join(HERE, "..", "finetuning", "runs", "bioclip2", "bioclip2_336_lr5e-6"))
OBSERVATIONS_DB = os.environ.get("OBSERVATIONS_DB", os.path.join(MODEL_CODE_DIR, "observations", "observations.db"))
CAMERA_URL = os.environ.get("TAPO_RTSP_URL", "").replace("/stream1", "/stream2")
DEVICE = os.environ.get("DEVICE")

DATA_DIR = os.path.join(HERE, "data")
FEEDER_DB = os.path.join(DATA_DIR, "karmnik.db")
FOOD_CSV = os.path.join(DATA_DIR, "przypisanie_karmy.csv")

sys.path.insert(0, os.path.abspath(MODEL_CODE_DIR))

from classifier import BirdClassifier
from detector import YoloBirdDetector
from monitor import crop_with_margin
from source import LiveStream

from feeder import CameraSync, Feeder


def load_polish_names():
    names = {}
    with open(FOOD_CSV, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            name = row["polish_name"]
            names[row["latin_name"]] = name[0].upper() + name[1:]
    return names


print("Ładowanie modelu...", flush=True)
classifier = BirdClassifier(RUN_DIR, DEVICE)
detector = YoloBirdDetector(device=DEVICE)
polish_names = load_polish_names()

feeder = Feeder(FEEDER_DB, FOOD_CSV)
camera_sync = CameraSync(feeder, OBSERVATIONS_DB)
camera_sync.sync_once()
camera_sync.start()

camera = None
if CAMERA_URL != "":
    camera = LiveStream(CAMERA_URL)

print("Backend gotowy.", flush=True)

app = FastAPI()


def polish_name(latin):
    if latin is None:
        return "Brak ptaka"
    if latin == "other":
        return "Inny obiekt / nie ptak"
    return polish_names.get(latin, latin)


def visit_json(visit):
    food_names = {}
    for food in feeder.foods():
        food_names[food["id"]] = food["name"]

    top5 = []
    for latin, probability in json.loads(visit["top5"]):
        top5.append({"latin_name": latin, "polish_name": polish_name(latin), "probability": probability})

    corrected_name = None
    if visit["corrected_to"] is not None:
        corrected_name = polish_name(visit["corrected_to"])

    image_url = None
    if visit["image_path"] is not None:
        image_url = "/api/visits/" + str(visit["id"]) + "/image"

    return {
        "id": visit["id"],
        "source": visit["source"],
        "observed_at": visit["observed_at"],
        "bird_detected": visit["bird_detected"] == 1,
        "latin_name": visit["latin"],
        "polish_name": polish_name(visit["latin"]),
        "confidence": visit["confidence"],
        "top5": top5,
        "frames": visit["frames"],
        "dispensed": visit["dispensed"] == 1,
        "food": food_names.get(visit["food_id"]),
        "grams": visit["grams"],
        "reason": visit["reason"],
        "corrected_to": visit["corrected_to"],
        "corrected_name": corrected_name,
        "image_url": image_url,
    }


@app.get("/api/species")
def species():
    assignments = feeder.assignments()
    result = []
    number = 1
    for latin in classifier.class_names:
        rule = assignments[latin]
        result.append({
            "id": number,
            "latin_name": latin,
            "polish_name": polish_name(latin),
            "food_id": rule["food_id"],
            "portion": rule["portion"],
        })
        number = number + 1
    return result


class Assignment(BaseModel):
    food_id: Optional[str]
    portion: float


@app.patch("/api/species/{latin}")
def change_species(latin: str, body: Assignment):
    return feeder.update_assignment(latin, body.food_id, body.portion)


@app.get("/api/foods")
def foods():
    return feeder.foods()


class Grams(BaseModel):
    grams: float


@app.post("/api/foods/{food_id}/dispense")
def dispense(food_id: str, body: Grams):
    food = feeder.food(food_id)
    if food["level"] < body.grams:
        raise HTTPException(400, "Za mało karmy: " + food["name"] + ".")
    return feeder.manual_dispense(food_id, body.grams)


class Level(BaseModel):
    level: float


@app.put("/api/foods/{food_id}/level")
def set_level(food_id: str, body: Level):
    return feeder.set_food_level(food_id, body.level)


class Settings(BaseModel):
    cooldown_minutes: float
    min_confidence: float


@app.get("/api/settings")
def get_settings():
    return feeder.settings()


@app.put("/api/settings")
def put_settings(body: Settings):
    return feeder.update_settings(body.cooldown_minutes, body.min_confidence)


@app.get("/api/visits")
def visits(limit: int = 200, after_id: int = 0, source: Optional[str] = None):
    result = []
    for visit in feeder.visits(limit, after_id, source):
        result.append(visit_json(visit))
    return result


@app.get("/api/visits/{visit_id}/image")
def visit_image(visit_id: int):
    visit = feeder.visit(visit_id)
    if visit["source"] == "kamera":
        folder = os.path.dirname(os.path.abspath(OBSERVATIONS_DB))
    else:
        folder = DATA_DIR
    return FileResponse(os.path.join(folder, visit["image_path"]))


class Correction(BaseModel):
    latin_name: str


@app.post("/api/visits/{visit_id}/correction")
def correct(visit_id: int, body: Correction):
    return visit_json(feeder.correct(visit_id, body.latin_name))


@app.post("/api/detect")
def detect(file: UploadFile = File(...)):
    data = file.file.read()
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    height = image.shape[0]
    width = image.shape[1]

    detections = detector(image)

    bird_detected = len(detections) > 0
    latin = None
    confidence = None
    top5 = []
    box = None

    if bird_detected:
        best = detections[0]
        crop = crop_with_margin(image, best.box, 0.15)
        probabilities = classifier.predict(crop)

        order = np.argsort(-probabilities)[:5]
        for i in order:
            top5.append((classifier.class_names[i], round(float(probabilities[i]), 4)))

        latin = top5[0][0]
        confidence = top5[0][1]
        box = list(best.box)

    now = datetime.now()
    day_folder = now.strftime("%Y-%m-%d")
    extension = os.path.splitext(file.filename)[1].lower()
    file_name = now.strftime("%H%M%S") + "_" + uuid.uuid4().hex[:6] + extension
    relative_path = "uploads/" + day_folder + "/" + file_name

    os.makedirs(os.path.join(DATA_DIR, "uploads", day_folder), exist_ok=True)
    with open(os.path.join(DATA_DIR, relative_path), "wb") as f:
        f.write(data)

    visit_time = now.isoformat(timespec="seconds")
    visit = feeder.add_visit("zdjęcie", visit_time, bird_detected, latin, confidence, top5, image_path=relative_path)

    answer = visit_json(visit)
    answer["box"] = box
    answer["image_size"] = [width, height]
    return answer


@app.get("/api/camera/status")
def camera_status():
    camera_visits = feeder.visits(1, 0, "kamera")
    count = feeder.query("SELECT COUNT(*) AS count FROM visits WHERE source = 'kamera'")[0]["count"]

    last = None
    if len(camera_visits) > 0:
        last = camera_visits[0]["observed_at"]

    return {"preview": camera is not None, "observations": count, "last": last}


def camera_frames():
    while True:
        frame = camera.frame
        if frame is not None:
            new_height = int(frame.shape[0] * 960 / frame.shape[1])
            small = cv2.resize(frame, (960, new_height))
            ok, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 75])
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg.tobytes() + b"\r\n"
        time.sleep(0.125)


@app.get("/api/camera/live")
def camera_live():
    return StreamingResponse(camera_frames(), media_type="multipart/x-mixed-replace; boundary=frame")
