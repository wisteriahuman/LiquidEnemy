"""Notification and display module for LiquidEnemy."""

import cv2
import numpy as np

from .yolo import Detection, DRINK_CLASSES, PC_CLASSES
from .risk_eval import DangerLevel


class Notifier:
    """Handles visual notifications and display rendering."""

    # Colors (BGR format)
    COLOR_DANGER = (0, 0, 255)  # Red
    COLOR_CAUTION = (0, 255, 255)  # Yellow (BGR)
    COLOR_SAFE = (0, 255, 0)  # Green
    COLOR_PC = (255, 255, 0)  # Cyan
    COLOR_WARNING_BG = (0, 0, 200)  # Dark red
    COLOR_CAUTION_BG = (0, 180, 255)  # Orange/yellow background

    def __init__(self, window_name: str = "LiquidEnemy"):
        """Initialize notifier.

        Args:
            window_name: Name for the OpenCV window
        """
        self._window_name = window_name

    def draw_detection(
        self,
        frame: np.ndarray,
        detection: Detection,
        is_dangerous: bool = False,
        level: DangerLevel | None = None,
    ) -> None:
        """Draw a detection bounding box on the frame.

        Args:
            frame: Image to draw on
            detection: Detection to visualize
            is_dangerous: Whether this detection is in danger state (legacy)
            level: Danger level for this detection (v2)
        """
        x1, y1, x2, y2 = map(int, detection.bbox)

        if detection.class_id in DRINK_CLASSES:
            # Use level if provided, otherwise fall back to is_dangerous
            if level is not None:
                if level == DangerLevel.DANGER:
                    color = self.COLOR_DANGER
                    thickness = 3
                elif level == DangerLevel.CAUTION:
                    color = self.COLOR_CAUTION
                    thickness = 3
                else:
                    color = self.COLOR_SAFE
                    thickness = 2
            elif is_dangerous:
                color = self.COLOR_DANGER
                thickness = 3
            else:
                color = self.COLOR_SAFE
                thickness = 2
        elif detection.class_id in PC_CLASSES:
            color = self.COLOR_PC
            thickness = 2
        else:
            color = (128, 128, 128)
            thickness = 1

        cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness)

        # Draw label
        label = f"{detection.class_name} {detection.confidence:.2f}"
        label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(
            frame,
            (x1, y1 - label_size[1] - 6),
            (x1 + label_size[0], y1),
            color,
            -1,
        )
        cv2.putText(
            frame,
            label,
            (x1, y1 - 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
        )

    def draw_danger_warning(self, frame: np.ndarray) -> None:
        """Draw DANGER warning overlay on the frame.

        Args:
            frame: Image to draw on
        """
        height, width = frame.shape[:2]

        # Semi-transparent overlay at top
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (width, 60), self.COLOR_WARNING_BG, -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)

        # DANGER text
        text = "DANGER!"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.5
        thickness = 3
        text_size, _ = cv2.getTextSize(text, font, font_scale, thickness)
        text_x = (width - text_size[0]) // 2
        text_y = 45

        # White text with black outline
        cv2.putText(frame, text, (text_x, text_y), font, font_scale, (0, 0, 0), thickness + 2)
        cv2.putText(frame, text, (text_x, text_y), font, font_scale, (255, 255, 255), thickness)

    def draw_caution_warning(self, frame: np.ndarray) -> None:
        """Draw CAUTION warning overlay on the frame.

        Args:
            frame: Image to draw on
        """
        height, width = frame.shape[:2]

        # Semi-transparent overlay at top
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (width, 60), self.COLOR_CAUTION_BG, -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

        # CAUTION text
        text = "CAUTION"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.5
        thickness = 3
        text_size, _ = cv2.getTextSize(text, font, font_scale, thickness)
        text_x = (width - text_size[0]) // 2
        text_y = 45

        # Black text with white outline
        cv2.putText(frame, text, (text_x, text_y), font, font_scale, (255, 255, 255), thickness + 2)
        cv2.putText(frame, text, (text_x, text_y), font, font_scale, (0, 0, 0), thickness)

    def draw_level_warning(self, frame: np.ndarray, level: DangerLevel) -> None:
        """Draw warning overlay based on danger level.

        Args:
            frame: Image to draw on
            level: Current danger level
        """
        if level == DangerLevel.DANGER:
            self.draw_danger_warning(frame)
        elif level == DangerLevel.CAUTION:
            self.draw_caution_warning(frame)
        # SAFE level: no overlay

    def draw_status(
        self,
        frame: np.ndarray,
        danger_counter: int,
        frames_required: int,
        level: DangerLevel | None = None,
        mode: str | None = None,
    ) -> None:
        """Draw status information on the frame.

        Args:
            frame: Image to draw on
            danger_counter: Current consecutive danger frames
            frames_required: Frames required to confirm danger
            level: Current danger level (v2)
            mode: Current operating mode (v2)
        """
        height = frame.shape[0]

        # Build status text
        if level is not None:
            level_names = {
                DangerLevel.SAFE: "SAFE",
                DangerLevel.CAUTION: "CAUTION",
                DangerLevel.DANGER: "DANGER",
            }
            status_text = f"Level: {level_names[level]}"
            if mode:
                status_text += f" | Mode: {mode}"
        else:
            status_text = f"Danger: {danger_counter}/{frames_required}"

        cv2.putText(
            frame,
            status_text,
            (10, height - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2,
        )

    def show(self, frame: np.ndarray) -> None:
        """Display the frame in a window.

        Args:
            frame: Frame to display
        """
        cv2.imshow(self._window_name, frame)

    def close(self) -> None:
        """Close all OpenCV windows."""
        cv2.destroyAllWindows()
