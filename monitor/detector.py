from ultralytics import YOLO

BIRD_CLASS = 14


class Detection:
    def __init__(self, box, confidence):
        self.box = box
        self.confidence = confidence


class YoloBirdDetector:
    def __init__(self, weights="yolov8s.pt", confidence=0.35, image_size=640, device=None):
        self.model = YOLO(weights)
        self.confidence = confidence
        self.image_size = image_size
        self.device = device

    def __call__(self, frame):
        results = self.model.predict(
            frame,
            classes=[BIRD_CLASS],
            conf=self.confidence,
            imgsz=self.image_size,
            device=self.device,
            verbose=False,
        )
        result = results[0]

        boxes = result.boxes.xyxy.cpu().numpy()
        scores = result.boxes.conf.cpu().numpy()

        detections = []
        for i in range(len(boxes)):
            x1 = int(boxes[i][0])
            y1 = int(boxes[i][1])
            x2 = int(boxes[i][2])
            y2 = int(boxes[i][3])
            detection = Detection((x1, y1, x2, y2), float(scores[i]))
            detections.append(detection)

        return detections
