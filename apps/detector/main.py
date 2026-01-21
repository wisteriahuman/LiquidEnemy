"""LiquidEnemy - Desk safety monitoring system.

Detects drinks getting too close to PC using webcam and YOLO.
"""

import os
import sys
from pathlib import Path

# Set Qt platform before importing cv2
os.environ["QT_QPA_PLATFORM"] = "xcb"

import cv2

from .camera import Camera
from .yolo import Detector
from .risk_eval import RiskEvaluator, DangerLevel
from .notifier import Notifier
from .arduino import ArduinoController, OperatingMode


def get_model_path() -> Path:
    """Get path to YOLO model file."""
    # Try relative to package first
    package_dir = Path(__file__).parent.parent.parent
    model_path = package_dir / "models" / "yolo11m.pt"
    if model_path.exists():
        return model_path
    # Fallback to current directory
    return Path("models/yolo11m.pt")


def main() -> int:
    """Main entry point.

    Returns:
        Exit code (0 for success)
    """
    print("LiquidEnemy v2 - Desk Safety Monitor")
    print("Controls:")
    print("  q - Quit")
    print("  n - Normal mode (full alerts)")
    print("  s - Silent mode (Arduino only)")
    print("  t - Test mode (always DANGER)")
    print()

    # Initialize components
    model_path = get_model_path()
    if not model_path.exists():
        print(f"Error: Model file not found at {model_path}")
        return 1

    camera = Camera(source=2)  # C270 HD WEBCAM (external USB)
    detector = Detector(model_path=model_path, confidence_threshold=0.6)
    risk_evaluator = RiskEvaluator(
        distance_threshold_px=100.0,
        consecutive_frames_required=5,
    )
    notifier = Notifier(window_name="LiquidEnemy")
    arduino = ArduinoController()

    # Operating mode
    current_mode = OperatingMode.NORMAL

    # Connect to Arduino (optional)
    arduino.connect()

    # Open camera
    if not camera.open():
        print("Error: Failed to open camera")
        return 1

    print("Camera opened successfully")
    print(f"Mode: {current_mode.value}")

    try:
        while camera.is_opened():
            # Read frame
            success, frame = camera.read()
            if not success or frame is None:
                break

            # Run detection
            detections = detector.detect(frame)
            drinks = detector.get_drinks(detections)
            pcs = detector.get_pcs(detections)

            # Evaluate risk using 3-level assessment (v2)
            current_level, drink_levels = risk_evaluator.evaluate_level(drinks, pcs)

            # Build a map of drink id -> level for drawing
            drink_level_map = {id(d): level for d, level in drink_levels}

            # Draw all detections with level information
            for detection in detections:
                level = drink_level_map.get(id(detection))
                notifier.draw_detection(frame, detection, level=level)

            # Draw warning overlay based on mode
            if current_mode == OperatingMode.TEST:
                # TEST mode: always show DANGER warning
                notifier.draw_level_warning(frame, DangerLevel.DANGER)
            elif current_mode == OperatingMode.NORMAL:
                # NORMAL mode: show warning based on current level
                notifier.draw_level_warning(frame, current_level)
            # SILENT mode: no visual warning

            # Draw status
            notifier.draw_status(
                frame,
                risk_evaluator.danger_counter,
                5,
                level=current_level,
                mode=current_mode.value,
            )

            # Update Arduino with level
            arduino.update_level(current_level, current_mode)

            # Read Arduino responses (for logging)
            response = arduino.read_response()
            if response:
                print(f"Arduino: {response}")

            # Show frame
            notifier.show(frame)

            # Check for key presses
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            elif key == ord("n"):
                current_mode = OperatingMode.NORMAL
                print(f"Mode changed: {current_mode.value}")
            elif key == ord("s"):
                current_mode = OperatingMode.SILENT
                print(f"Mode changed: {current_mode.value}")
            elif key == ord("t"):
                current_mode = OperatingMode.TEST
                print(f"Mode changed: {current_mode.value}")

    finally:
        # Cleanup
        camera.release()
        arduino.disconnect()
        notifier.close()

    print("Goodbye!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
