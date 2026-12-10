import os
import threading
import time
from datetime import datetime, timedelta

import cv2

os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"


class LiveStream:
    def __init__(self, address):
        self.address = address
        self.capture = cv2.VideoCapture(address)
        self.frame = None
        self.frame_number = 0
        self.running = True
        self.thread = threading.Thread(target=self.read_frames, daemon=True)
        self.thread.start()

    def read_frames(self):
        while self.running:
            ok, frame = self.capture.read()
            if ok:
                self.frame = frame
                self.frame_number = self.frame_number + 1
            else:
                time.sleep(1)
                self.capture = cv2.VideoCapture(self.address)

    def __iter__(self):
        last_number = 0
        while self.running:
            if self.frame_number != last_number:
                last_number = self.frame_number
                yield self.frame, time.monotonic(), datetime.now()
            else:
                time.sleep(0.01)

    def close(self):
        self.running = False


class FileSource:
    def __init__(self, path):
        self.capture = cv2.VideoCapture(path)
        self.fps = self.capture.get(cv2.CAP_PROP_FPS)

    def __iter__(self):
        start = datetime.now()
        frame_number = 0
        while True:
            ok, frame = self.capture.read()
            if not ok:
                return
            t = frame_number / self.fps
            yield frame, t, start + timedelta(seconds=t)
            frame_number = frame_number + 1

    def close(self):
        self.capture.release()


def open_source(source):
    if source.startswith("rtsp://") or source.startswith("http"):
        return LiveStream(source)
    return FileSource(source)
