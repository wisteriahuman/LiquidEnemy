"""YOLO detection wrapper for LiquidEnemy."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from ultralytics import YOLO


@dataclass
class Detection:
    """Represents a detected object."""

    class_id: int
    class_name: str
    confidence: float
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2

    @property
    def center(self) -> tuple[float, float]:
        """Calculate center point of bounding box."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    @property
    def width(self) -> float:
        """Width of bounding box."""
        return self.bbox[2] - self.bbox[0]

    @property
    def height(self) -> float:
        """Height of bounding box."""
        return self.bbox[3] - self.bbox[1]


# COCO class IDs for target objects
CLASS_IDS = {
    39: "bottle",
    40: "wine glass",
    41: "cup",
    62: "tv",  # monitor in COCO
    63: "laptop",
}

DRINK_CLASSES = {39, 40, 41}  # bottle, wine glass, cup
PC_CLASSES = {62, 63}  # tv (monitor), laptop


class Detector:
    """YOLO-based object detector."""

    def __init__(
        self,
        model_path: str | Path = "models/yolo11n.pt",
        confidence_threshold: float = 0.6,
    ):
        """Initialize detector.

        Args:
            model_path: Path to YOLO model weights
            confidence_threshold: Minimum confidence for detections (default: 0.6)
        """
        self._model = YOLO(str(model_path))
        self._confidence_threshold = confidence_threshold

    def detect(self, frame: np.ndarray) -> list[Detection]:
        """Run detection on a frame.

        Args:
            frame: Input image as numpy array (BGR format)

        Returns:
            List of Detection objects for target classes above confidence threshold
        """
        results = self._model(frame, verbose=False)
        detections = []

        for result in results:
            for box in result.boxes:
                class_id = int(box.cls)
                confidence = float(box.conf)

                # Filter by target classes and confidence
                if class_id not in CLASS_IDS:
                    continue
                if confidence < self._confidence_threshold:
                    continue

                bbox = tuple(box.xyxy[0].tolist())
                detection = Detection(
                    class_id=class_id,
                    class_name=CLASS_IDS[class_id],
                    confidence=confidence,
                    bbox=bbox,
                )
                detections.append(detection)

        return detections

    def get_drinks(self, detections: list[Detection]) -> list[Detection]:
        """Filter detections to only drinks."""
        return [d for d in detections if d.class_id in DRINK_CLASSES]

    def get_pcs(self, detections: list[Detection]) -> list[Detection]:
        """Filter detections to only PC devices."""
        return [d for d in detections if d.class_id in PC_CLASSES]
