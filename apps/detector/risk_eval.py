"""Risk evaluation logic for LiquidEnemy."""

import math
from enum import IntEnum

from .yolo import Detection


class DangerLevel(IntEnum):
    """Danger level enumeration for 3-stage risk assessment."""

    SAFE = 0  # No drink or distance > 150px
    CAUTION = 1  # Distance 50-150px (getting close)
    DANGER = 2  # BBox overlap or distance < 50px


class RiskEvaluator:
    """Evaluates danger risk based on drink proximity to PC."""

    # Distance thresholds for 3-level assessment
    DANGER_THRESHOLD_PX = 50.0  # < 50px or overlap = DANGER
    CAUTION_THRESHOLD_PX = 150.0  # 50-150px = CAUTION, > 150px = SAFE

    def __init__(
        self,
        distance_threshold_px: float = 100.0,
        consecutive_frames_required: int = 5,
    ):
        """Initialize risk evaluator.

        Args:
            distance_threshold_px: Maximum distance in pixels to consider dangerous (legacy)
            consecutive_frames_required: Number of consecutive danger frames to confirm
        """
        self._distance_threshold = distance_threshold_px
        self._frames_required = consecutive_frames_required
        self._danger_counter = 0
        self._danger_confirmed = False
        self._current_level = DangerLevel.SAFE
        self._level_counter = 0  # Counter for level persistence

    def _boxes_overlap_horizontal(
        self, drink: Detection, pc: Detection
    ) -> bool:
        """Check if drink bbox intrudes into PC bbox horizontally."""
        dx1, _, dx2, _ = drink.bbox
        px1, _, px2, _ = pc.bbox
        # Overlap if drink's right edge is past PC's left edge
        # AND drink's left edge is before PC's right edge
        return dx2 > px1 and dx1 < px2

    def _center_distance(self, drink: Detection, pc: Detection) -> float:
        """Calculate distance between bbox centers."""
        dc = drink.center
        pc_center = pc.center
        return math.sqrt((dc[0] - pc_center[0]) ** 2 + (dc[1] - pc_center[1]) ** 2)

    def _bbox_edge_distance(self, drink: Detection, pc: Detection) -> float:
        """Calculate minimum edge-to-edge distance between two bboxes.

        This provides more accurate proximity detection than center distance,
        especially when objects have very different sizes (e.g., large monitor
        vs small cup).

        Args:
            drink: Detection of a drink object
            pc: Detection of a PC object

        Returns:
            Distance in pixels. Negative value means overlap.
        """
        dx1, dy1, dx2, dy2 = drink.bbox
        px1, py1, px2, py2 = pc.bbox

        # X-axis distance
        if dx2 < px1:  # drink is to the left of pc
            x_dist = px1 - dx2
        elif dx1 > px2:  # drink is to the right of pc
            x_dist = dx1 - px2
        else:  # overlapping on X-axis
            x_dist = 0

        # Y-axis distance
        if dy2 < py1:  # drink is above pc
            y_dist = py1 - dy2
        elif dy1 > py2:  # drink is below pc
            y_dist = dy1 - py2
        else:  # overlapping on Y-axis
            y_dist = 0

        # Both axes overlapping means bboxes overlap
        if x_dist == 0 and y_dist == 0:
            # Return negative value representing overlap depth
            x_overlap = min(dx2, px2) - max(dx1, px1)
            y_overlap = min(dy2, py2) - max(dy1, py1)
            return -min(x_overlap, y_overlap)

        # Only one axis overlapping - return the other axis distance
        if x_dist == 0:
            return y_dist
        if y_dist == 0:
            return x_dist

        # Diagonal case - return Euclidean distance
        return math.sqrt(x_dist**2 + y_dist**2)

    def is_drink_near_pc(self, drink: Detection, pcs: list[Detection]) -> bool:
        """Check if a drink is dangerously close to any PC.

        Args:
            drink: Detection of a drink object
            pcs: List of PC detections

        Returns:
            True if drink is too close to any PC
        """
        for pc in pcs:
            # Check horizontal intrusion
            if self._boxes_overlap_horizontal(drink, pc):
                return True
            # Check center distance
            if self._center_distance(drink, pc) < self._distance_threshold:
                return True
        return False

    def get_drink_danger_level(
        self, drink: Detection, pcs: list[Detection]
    ) -> DangerLevel:
        """Get the danger level for a specific drink relative to PCs.

        Uses edge-to-edge distance calculation for accurate proximity detection.
        This ensures CAUTION level triggers when a drink is approaching a PC,
        rather than jumping directly from SAFE to DANGER due to horizontal
        overlap with wide monitors.

        Args:
            drink: Detection of a drink object
            pcs: List of PC detections

        Returns:
            DangerLevel for the drink
        """
        if not pcs:
            return DangerLevel.SAFE

        min_edge_distance = float("inf")

        for pc in pcs:
            edge_dist = self._bbox_edge_distance(drink, pc)
            min_edge_distance = min(min_edge_distance, edge_dist)

        # Determine level based on edge-to-edge distance
        # Negative distance means overlap, which is DANGER
        if min_edge_distance <= self.DANGER_THRESHOLD_PX:
            return DangerLevel.DANGER
        elif min_edge_distance <= self.CAUTION_THRESHOLD_PX:
            return DangerLevel.CAUTION
        else:
            return DangerLevel.SAFE

    def evaluate(
        self, drinks: list[Detection], pcs: list[Detection]
    ) -> tuple[bool, list[Detection]]:
        """Evaluate danger state for current frame.

        Args:
            drinks: List of detected drink objects
            pcs: List of detected PC objects

        Returns:
            Tuple of (danger_confirmed, dangerous_drinks)
            - danger_confirmed: True if danger persisted for required frames
            - dangerous_drinks: List of drinks that are too close to PCs
        """
        dangerous_drinks = []

        for drink in drinks:
            if self.is_drink_near_pc(drink, pcs):
                dangerous_drinks.append(drink)

        # Update consecutive frame counter
        if dangerous_drinks:
            self._danger_counter += 1
        else:
            self._danger_counter = 0
            self._danger_confirmed = False

        # Confirm danger after N consecutive frames
        if self._danger_counter >= self._frames_required:
            self._danger_confirmed = True

        return self._danger_confirmed, dangerous_drinks

    def evaluate_level(
        self, drinks: list[Detection], pcs: list[Detection]
    ) -> tuple[DangerLevel, list[tuple[Detection, DangerLevel]]]:
        """Evaluate danger level for current frame (3-stage assessment).

        Args:
            drinks: List of detected drink objects
            pcs: List of detected PC objects

        Returns:
            Tuple of (overall_level, drink_levels)
            - overall_level: Highest danger level across all drinks
            - drink_levels: List of (drink, level) tuples
        """
        if not drinks or not pcs:
            self._current_level = DangerLevel.SAFE
            self._level_counter = 0
            return DangerLevel.SAFE, []

        drink_levels: list[tuple[Detection, DangerLevel]] = []
        max_level = DangerLevel.SAFE

        for drink in drinks:
            level = self.get_drink_danger_level(drink, pcs)
            drink_levels.append((drink, level))
            if level > max_level:
                max_level = level

        # Update level with frame persistence
        if max_level >= self._current_level:
            # Level increased or same - update immediately
            if max_level > self._current_level:
                self._level_counter = 1
            else:
                self._level_counter += 1
            self._current_level = max_level
        else:
            # Level decreased - require persistence before lowering
            self._level_counter += 1
            if self._level_counter >= self._frames_required:
                self._current_level = max_level
                self._level_counter = 0

        # Update legacy danger_confirmed for backward compatibility
        self._danger_confirmed = self._current_level == DangerLevel.DANGER and \
            self._level_counter >= self._frames_required

        return self._current_level, drink_levels

    def reset(self) -> None:
        """Reset danger state."""
        self._danger_counter = 0
        self._danger_confirmed = False
        self._current_level = DangerLevel.SAFE
        self._level_counter = 0

    @property
    def danger_counter(self) -> int:
        """Current consecutive danger frame count."""
        return self._danger_counter

    @property
    def is_danger_confirmed(self) -> bool:
        """Whether danger has been confirmed."""
        return self._danger_confirmed

    @property
    def current_level(self) -> DangerLevel:
        """Current danger level."""
        return self._current_level
