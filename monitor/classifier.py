import json
import os
import sys

import cv2
import numpy as np
import torch

FINETUNING_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "finetuning")
sys.path.insert(0, os.path.abspath(FINETUNING_DIR))

import train_classifier


class BirdClassifier:
    def __init__(self, run_dir, device=None):
        if device is None:
            if torch.cuda.is_available():
                device = "cuda"
            else:
                device = "cpu"
        self.device = device

        with open(os.path.join(run_dir, "config.json"), encoding="utf-8") as f:
            config = json.load(f)

        checkpoint = torch.load(os.path.join(run_dir, "best.pt"), map_location="cpu")
        self.class_names = list(checkpoint["classes"])

        model, _ = train_classifier.build_model(
            config["model"],
            self.class_names,
            pretrained=False,
            template=config.get("template", train_classifier.DEFAULT_TEMPLATE),
            image_size=config.get("image_size"),
        )
        model.load_state_dict(checkpoint["model"])
        model = model.to(self.device)
        model.eval()
        self.model = model

        data_config = config["data_config"]
        self.size = data_config["input_size"][2]
        self.mean = np.array(data_config["mean"], dtype=np.float32)
        self.std = np.array(data_config["std"], dtype=np.float32)

        print("Klasyfikator:", config["model"], self.size, "px,", len(self.class_names), "gatunków,", self.device)

    def _prepare(self, crop_bgr):
        rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
        height = rgb.shape[0]
        width = rgb.shape[1]

        side = max(height, width)
        background_color = (self.mean * 255).astype(np.uint8)
        canvas = np.empty((side, side, 3), dtype=np.uint8)
        canvas[:] = background_color

        top = (side - height) // 2
        left = (side - width) // 2
        canvas[top:top + height, left:left + width] = rgb

        resized = cv2.resize(canvas, (self.size, self.size), interpolation=cv2.INTER_CUBIC)

        pixels = resized.astype(np.float32)
        pixels = pixels / 255.0
        pixels = pixels - self.mean
        pixels = pixels / self.std

        tensor = torch.from_numpy(pixels)
        tensor = tensor.permute(2, 0, 1)
        tensor = tensor.unsqueeze(0)
        return tensor

    def predict(self, crop_bgr):
        photo = self._prepare(crop_bgr)
        photo = photo.to(self.device)

        with torch.inference_mode():
            output = self.model(photo)

        scores = output.float()[0].cpu().numpy()

        scores = scores - scores.max()
        probabilities = np.exp(scores)
        probabilities = probabilities / probabilities.sum()
        return probabilities
