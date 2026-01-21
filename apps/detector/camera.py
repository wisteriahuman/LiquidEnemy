"""Camera handling module for LiquidEnemy."""

import cv2
import numpy as np


class Camera:
    """Wrapper for OpenCV VideoCapture with resource management."""

    def __init__(self, source: int = 0):
        """Initialize camera.

        Args:
            source: Camera device index (default: 0)
        """
        self._source = source
        self._cap: cv2.VideoCapture | None = None

    def open(self) -> bool:
        """Open camera connection.

        Returns:
            True if camera opened successfully
        """
        self._cap = cv2.VideoCapture(self._source)
        return self._cap.isOpened()

    def read(self) -> tuple[bool, np.ndarray | None]:
        """Read a frame from the camera.

        Returns:
            Tuple of (success, frame). Frame is None if read failed.
        """
        if self._cap is None:
            return False, None
        ret, frame = self._cap.read()
        if not ret:
            return False, None
        return True, frame

    def release(self) -> None:
        """Release camera resources."""
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def is_opened(self) -> bool:
        """Check if camera is open."""
        return self._cap is not None and self._cap.isOpened()

    def __enter__(self) -> "Camera":
        """Context manager entry."""
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.release()


class MockCamera:
    """Mock camera for testing without physical hardware."""

    def __init__(self, frames: list[np.ndarray] | None = None):
        """Initialize mock camera.

        Args:
            frames: List of frames to return. If None, generates blank frames.
        """
        self._frames = frames or []
        self._index = 0
        self._opened = False

    def open(self) -> bool:
        """Simulate opening camera."""
        self._opened = True
        self._index = 0
        return True

    def read(self) -> tuple[bool, np.ndarray | None]:
        """Return next frame from the mock frame list."""
        if not self._opened:
            return False, None
        if not self._frames:
            # Return a blank 640x480 frame
            return True, np.zeros((480, 640, 3), dtype=np.uint8)
        if self._index >= len(self._frames):
            return False, None
        frame = self._frames[self._index]
        self._index += 1
        return True, frame

    def release(self) -> None:
        """Simulate releasing camera."""
        self._opened = False

    def is_opened(self) -> bool:
        """Check if mock camera is open."""
        return self._opened

    def __enter__(self) -> "MockCamera":
        """Context manager entry."""
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.release()
