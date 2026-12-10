def iou(a, b):
    overlap_width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    overlap_height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    overlap = overlap_width * overlap_height

    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - overlap

    return overlap / union


def centre_inside(box, other_box):
    centre_x = (box[0] + box[2]) / 2
    centre_y = (box[1] + box[3]) / 2
    inside_x = other_box[0] <= centre_x <= other_box[2]
    inside_y = other_box[1] <= centre_y <= other_box[3]
    return inside_x and inside_y


class Track:
    def __init__(self, id, box, first_dt, last_t):
        self.id = id
        self.box = box
        self.first_dt = first_dt
        self.last_t = last_t
        self.detections = 1
        self.prob_sum = None
        self.classified = 0
        self.pending = 0
        self.last_submitted_t = -1000
        self.best_crop = None
        self.best_confidence = -1

    def wants_classification(self, t, max_classifications, min_gap):
        if self.pending > 0:
            return False
        if self.classified >= max_classifications:
            return False
        if t - self.last_submitted_t < min_gap:
            return False
        return True

    def mark_submitted(self, t):
        self.pending = self.pending + 1
        self.last_submitted_t = t

    def add_classification(self, probabilities):
        if self.prob_sum is None:
            self.prob_sum = probabilities.copy()
        else:
            self.prob_sum = self.prob_sum + probabilities
        self.classified = self.classified + 1
        self.pending = self.pending - 1

    def mean_probs(self):
        return self.prob_sum / self.classified

    def offer_photo(self, crop, confidence):
        if confidence > self.best_confidence:
            self.best_crop = crop
            self.best_confidence = confidence


class Tracker:
    def __init__(self, iou_threshold=0.3, timeout=5.0):
        self.iou_threshold = iou_threshold
        self.timeout = timeout
        self.tracks = []
        self._next_id = 1

    def update(self, boxes, t, dt):
        pairs = []

        for box_number in range(len(boxes)):
            box = boxes[box_number]

            for track in self.tracks:
                overlap = iou(box, track.box)
                if overlap >= self.iou_threshold or centre_inside(box, track.box):
                    if overlap < 0.000001:
                        overlap = 0.000001
                    pairs.append((overlap, box_number, track))

        def get_overlap(pair):
            return pair[0]

        pairs.sort(key=get_overlap, reverse=True)

        used_boxes = set()
        used_tracks = set()
        result = []

        for pair in pairs:
            box_number = pair[1]
            track = pair[2]

            if box_number in used_boxes or track.id in used_tracks:
                continue

            used_boxes.add(box_number)
            used_tracks.add(track.id)
            track.box = boxes[box_number]
            track.last_t = t
            track.detections = track.detections + 1

            result.append((track, box_number))

        for box_number in range(len(boxes)):
            if box_number not in used_boxes:
                new_track = Track(id=self._next_id, box=boxes[box_number], first_dt=dt, last_t=t)
                self._next_id = self._next_id + 1

                self.tracks.append(new_track)
                result.append((new_track, box_number))

        return result

    def pop_finished(self, t, everything=False):
        finished = []
        still_here = []

        for track in self.tracks:
            if everything or t - track.last_t > self.timeout:
                finished.append(track)
            else:
                still_here.append(track)

        self.tracks = still_here
        return finished
