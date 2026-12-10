import argparse
import os
import queue
import threading
import time
from datetime import datetime

import cv2
import numpy as np

from database import ObservationDatabase
from source import open_source
from tracker import Tracker

INTERVAL = 0.2
TIMEOUT = 5.0
MIN_DETECTIONS = 2
MAX_CLASSIFICATIONS = 5
CLASSIFY_GAP = 0.3
MARGIN = 0.15
IOU_THRESHOLD = 0.3
MAX_QUEUE = 8


class ClassificationWorker:
    def __init__(self, classifier):
        self.classifier = classifier
        self.names = classifier.class_names

        self.queue = queue.PriorityQueue()
        self.photo_number = 0

        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def submit(self, track, crop, t):
        if track.classified == 0:
            priority = 0
        else:
            priority = 1

        if priority == 1 and self.queue.qsize() >= MAX_QUEUE:
            return

        track.mark_submitted(t)

        self.photo_number = self.photo_number + 1
        self.queue.put((priority, self.photo_number, track, crop, t))

    def _loop(self):
        while True:
            item = self.queue.get()
            track = item[2]
            crop = item[3]

            if track is None:
                return

            started = time.monotonic()
            probabilities = self.classifier.predict(crop)
            track.add_classification(probabilities)
            seconds = time.monotonic() - started

            print_classification(track, self.names, seconds)

    def close(self):
        self.photo_number = self.photo_number + 1
        self.queue.put((99, self.photo_number, None, None, 0))
        self.thread.join()


def crop_with_margin(frame, box, margin):
    x1, y1, x2, y2 = box
    margin_x = int((x2 - x1) * margin)
    margin_y = int((y2 - y1) * margin)
    height = frame.shape[0]
    width = frame.shape[1]

    top = max(0, y1 - margin_y)
    bottom = min(height, y2 + margin_y)
    left = max(0, x1 - margin_x)
    right = min(width, x2 + margin_x)

    return frame[top:bottom, left:right].copy()


def top5_text(track, class_names):
    probabilities = track.mean_probs()
    order = np.argsort(-probabilities)[:5]

    parts = []
    for i in order:
        parts.append(class_names[i] + " " + format(probabilities[i], ".2f"))

    return "; ".join(parts)


def print_classification(track, class_names, seconds):
    probabilities = track.mean_probs()
    best = int(np.argmax(probabilities))
    now = datetime.now().strftime("%H:%M:%S")
    percent = round(probabilities[best] * 100)
    print("[" + now + "] ptak #" + str(track.id) + ": " + class_names[best] + " (" + str(percent) + "%, zdjęcie "
          + str(track.classified) + ", " + format(seconds, ".1f") + " s)", flush=True)


def save_visit(track, class_names, database):
    if track.classified == 0:
        return

    probabilities = track.mean_probs()
    best = int(np.argmax(probabilities))
    species = class_names[best]
    confidence = probabilities[best]

    row_id = database.add(species, confidence, top5_text(track, class_names), track.first_dt, track.best_crop,
                          track.detections)

    print("ZAPISANO #" + str(row_id) + ": " + species + " (" + str(round(confidence * 100)) + "%), "
          + track.first_dt.strftime("%Y-%m-%d %H:%M:%S") + ", klatek: " + str(track.detections), flush=True)


def draw(frame, tracker, class_names, t):
    image = frame.copy()

    for track in tracker.tracks:
        if t - track.last_t > 1.0:
            continue

        x1, y1, x2, y2 = track.box
        if track.classified == 0:
            label = "..."
        else:
            probabilities = track.mean_probs()
            best = int(np.argmax(probabilities))
            label = class_names[best] + " " + str(round(probabilities[best] * 100)) + "%"

        cv2.rectangle(image, (x1, y1), (x2, y2), (0, 200, 0), 3)
        cv2.putText(image, label, (x1, max(30, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 200, 0), 2)

    if image.shape[1] > 1280:
        new_height = int(image.shape[0] * 1280 / image.shape[1])
        image = cv2.resize(image, (1280, new_height))

    return image


def run(frames, detector, classifier, database, show=False):
    tracker = Tracker(IOU_THRESHOLD, TIMEOUT)
    worker = ClassificationWorker(classifier)
    names = classifier.class_names
    closing = []
    last_processed = -1000
    t = 0

    try:
        for frame, t, moment in frames:
            if t - last_processed < INTERVAL - 0.001:
                continue
            last_processed = t

            detections = detector(frame)

            boxes = []
            for detection in detections:
                boxes.append(detection.box)

            for track, box_number in tracker.update(boxes, t, moment):
                detection = detections[box_number]
                crop = crop_with_margin(frame, detection.box, MARGIN)
                track.offer_photo(crop, detection.confidence)

                if track.detections >= MIN_DETECTIONS and track.wants_classification(t, MAX_CLASSIFICATIONS,
                                                                                      CLASSIFY_GAP):
                    if track.classified == 0:
                        photo = crop
                    else:
                        photo = track.best_crop
                    worker.submit(track, photo, t)

            for track in tracker.pop_finished(t):
                closing.append(track)

            for track in list(closing):
                if track.pending == 0:
                    closing.remove(track)
                    save_visit(track, names, database)

            if show:
                cv2.imshow("karmnik (q = koniec)", draw(frame, tracker, names, t))
                if cv2.waitKey(1) == ord("q"):
                    break
    except KeyboardInterrupt:
        print("Zatrzymywanie...")

    worker.close()

    for track in tracker.pop_finished(t, everything=True):
        closing.append(track)
    for track in closing:
        save_visit(track, names, database)

    if show:
        cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=os.environ.get("TAPO_RTSP_URL"))
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--database", default="observations/observations.db")
    parser.add_argument("--detector-weights", default="yolov8s.pt")
    parser.add_argument("--device", default=None)
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()

    from classifier import BirdClassifier
    from detector import YoloBirdDetector

    classifier = BirdClassifier(args.run_dir, args.device)
    detector = YoloBirdDetector(args.detector_weights, device=args.device)
    database = ObservationDatabase(args.database)
    source = open_source(args.source)

    print("Start. Ctrl+C kończy pracę.", flush=True)
    run(source, detector, classifier, database, args.show)

    source.close()
    database.close()


if __name__ == "__main__":
    main()
