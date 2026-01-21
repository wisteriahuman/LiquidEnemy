"""Arduino serial communication module for LiquidEnemy."""

from enum import Enum

import serial
import serial.tools.list_ports

from .risk_eval import DangerLevel


class OperatingMode(Enum):
    """Operating mode for the system."""

    NORMAL = "NORMAL"  # Full visual + Arduino alerts
    SILENT = "SILENT"  # Arduino only (no screen warning)
    TEST = "TEST"  # Always sends DANGER level


class ArduinoController:
    """Handles serial communication with Arduino."""

    BAUD_RATE = 115200

    # Legacy commands (v1 compatibility)
    DANGER_COMMAND = b"DANGER\n"
    SAFE_COMMAND = b"SAFE\n"

    # v2 level commands
    LEVEL_COMMANDS = {
        DangerLevel.SAFE: b"LEVEL:0\n",
        DangerLevel.CAUTION: b"LEVEL:1\n",
        DangerLevel.DANGER: b"LEVEL:2\n",
    }

    def __init__(self, port: str | None = None):
        """Initialize Arduino controller.

        Args:
            port: Serial port path. If None, auto-detect Arduino.
        """
        self._port = port
        self._serial: serial.Serial | None = None
        self._connected = False
        self._last_state: bool | None = None
        self._last_level: DangerLevel | None = None

    def connect(self) -> bool:
        """Connect to Arduino.

        Returns:
            True if connection successful
        """
        import time

        port = self._port or self._auto_detect_port()
        if port is None:
            print("Warning: No Arduino detected. Running without Arduino.")
            return False

        try:
            self._serial = serial.Serial(port, self.BAUD_RATE, timeout=1)
            self._connected = True
            print(f"Connected to Arduino on {port}")

            # Wait for Arduino to reset after serial connection
            print("Waiting for Arduino to initialize...")
            time.sleep(2)

            # Read any startup messages from Arduino
            while self._serial.in_waiting > 0:
                line = self._serial.readline().decode("utf-8").strip()
                print(f"Arduino: {line}")

            return True
        except serial.SerialException as e:
            print(f"Warning: Failed to connect to Arduino on {port}: {e}")
            return False

    def _auto_detect_port(self) -> str | None:
        """Auto-detect Arduino serial port.

        Returns:
            Port path if found, None otherwise
        """
        ports = serial.tools.list_ports.comports()
        for port in ports:
            # Common Arduino identifiers
            if any(
                keyword in (port.description or "").lower()
                for keyword in ["arduino", "ch340", "cp210", "ftdi", "usb serial"]
            ):
                return port.device
            # Also check for common USB vendor IDs
            if port.vid in [0x2341, 0x1A86, 0x10C4, 0x0403]:  # Arduino, CH340, CP210x, FTDI
                return port.device
        return None

    def send_danger(self) -> None:
        """Send DANGER signal to Arduino."""
        if self._connected and self._serial and self._last_state is not True:
            try:
                self._serial.write(self.DANGER_COMMAND)
                self._last_state = True
            except serial.SerialException as e:
                print(f"Warning: Failed to send DANGER: {e}")
                self._handle_disconnect()

    def send_safe(self) -> None:
        """Send SAFE signal to Arduino."""
        if self._connected and self._serial and self._last_state is not False:
            try:
                self._serial.write(self.SAFE_COMMAND)
                self._last_state = False
            except serial.SerialException as e:
                print(f"Warning: Failed to send SAFE: {e}")
                self._handle_disconnect()

    def send_level(self, level: DangerLevel) -> None:
        """Send danger level to Arduino (v2 protocol).

        Args:
            level: Danger level to send
        """
        if not self._connected or not self._serial:
            return

        # Only send if level changed
        if self._last_level == level:
            return

        try:
            command = self.LEVEL_COMMANDS[level]
            self._serial.write(command)
            self._serial.flush()  # Ensure data is sent immediately
            self._last_level = level
            print(f"Sent to Arduino: {command.decode().strip()}")
        except serial.SerialException as e:
            print(f"Warning: Failed to send level {level}: {e}")
            self._handle_disconnect()

    def update(self, is_danger: bool) -> None:
        """Update Arduino state based on danger status.

        Args:
            is_danger: True if danger detected
        """
        if is_danger:
            self.send_danger()
        else:
            self.send_safe()

    def update_level(self, level: DangerLevel, mode: OperatingMode = OperatingMode.NORMAL) -> None:
        """Update Arduino state based on danger level (v2).

        Args:
            level: Current danger level
            mode: Operating mode
        """
        # In TEST mode, always send DANGER
        if mode == OperatingMode.TEST:
            self.send_level(DangerLevel.DANGER)
        else:
            self.send_level(level)

    def read_response(self) -> str | None:
        """Read response from Arduino if available.

        Returns:
            Response string or None if no data
        """
        if not self._connected or not self._serial:
            return None

        try:
            if self._serial.in_waiting > 0:
                line = self._serial.readline().decode("utf-8").strip()
                return line
        except serial.SerialException:
            pass
        return None

    def _handle_disconnect(self) -> None:
        """Handle disconnection gracefully."""
        self._connected = False
        if self._serial:
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None

    def disconnect(self) -> None:
        """Disconnect from Arduino."""
        if self._serial:
            try:
                # Send safe state before disconnecting (v2 protocol)
                self._serial.write(self.LEVEL_COMMANDS[DangerLevel.SAFE])
                self._serial.close()
            except Exception:
                pass
            self._serial = None
        self._connected = False
        self._last_state = None
        self._last_level = None

    @property
    def is_connected(self) -> bool:
        """Check if Arduino is connected."""
        return self._connected

    def __enter__(self) -> "ArduinoController":
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.disconnect()
