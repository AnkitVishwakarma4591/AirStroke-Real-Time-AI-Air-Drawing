from __future__ import annotations

import colorsys
import random
from typing import Optional, Tuple

import cv2
import numpy as np

Point = Tuple[int, int]
Color = Tuple[int, int, int]  # BGR


class DrawingEngine:
    """Maintains a transparent drawing layer and renders it with a neon glow."""

    def __init__(self, frame_shape: tuple[int, int, int], thickness: int = 5) -> None:
        height, width = frame_shape[:2]
        self.canvas = np.zeros((height, width, 3), dtype=np.uint8)
        self.thickness = thickness
        self.previous_point: Optional[Point] = None
        self.previous_midpoint: Optional[Point] = None

        # Undo/Redo stacks (limit to 20 snapshots)
        self.undo_stack: list[np.ndarray] = []
        self.redo_stack: list[np.ndarray] = []

        # Brush style state ("solid", "rainbow", "spray")
        self.brush_style = "solid"
        self.rainbow_hue = 0

    def reset(self) -> None:
        self.canvas.fill(0)
        self.previous_point = None
        self.previous_midpoint = None
        self.undo_stack.clear()
        self.redo_stack.clear()

    def resize_if_needed(self, frame_shape: tuple[int, int, int]) -> None:
        height, width = frame_shape[:2]
        if self.canvas.shape[:2] == (height, width):
            return

        resized = np.zeros((height, width, 3), dtype=np.uint8)
        old_height, old_width = self.canvas.shape[:2]
        copy_height = min(height, old_height)
        copy_width = min(width, old_width)
        resized[:copy_height, :copy_width] = self.canvas[:copy_height, :copy_width]
        self.canvas = resized
        self.previous_point = None
        self.previous_midpoint = None

    def set_thickness(self, thickness: int) -> None:
        self.thickness = max(1, min(40, thickness))

    def set_brush_style(self, style: str) -> None:
        if style in ("solid", "rainbow", "spray"):
            self.brush_style = style

    def save_state_to_undo(self) -> None:
        self.undo_stack.append(self.canvas.copy())
        if len(self.undo_stack) > 20:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def undo(self) -> bool:
        if self.undo_stack:
            self.redo_stack.append(self.canvas.copy())
            self.canvas = self.undo_stack.pop()
            self.previous_point = None
            self.previous_midpoint = None
            return True
        return False

    def redo(self) -> bool:
        if self.redo_stack:
            self.undo_stack.append(self.canvas.copy())
            self.canvas = self.redo_stack.pop()
            self.previous_point = None
            self.previous_midpoint = None
            return True
        return False

    def start_or_continue_stroke(self, point: Point, color: Color) -> None:
        active_color = color

        # Rainbow effect
        if self.brush_style == "rainbow":
            self.rainbow_hue = (self.rainbow_hue + 3) % 360
            r, g, b = colorsys.hsv_to_rgb(self.rainbow_hue / 360.0, 1.0, 1.0)
            active_color = (int(b * 255), int(g * 255), int(r * 255))

        # Spray Can effect
        if self.brush_style == "spray":
            self.previous_point = None
            self.previous_midpoint = None
            radius = self.thickness * 1.5
            num_points = max(10, self.thickness * 2)
            for _ in range(num_points):
                r_offset = random.uniform(0, radius)
                theta = random.uniform(0, 2 * np.pi)
                px = int(point[0] + r_offset * np.cos(theta))
                py = int(point[1] + r_offset * np.sin(theta))
                if 0 <= px < self.canvas.shape[1] and 0 <= py < self.canvas.shape[0]:
                    cv2.circle(self.canvas, (px, py), max(1, self.thickness // 8), active_color, -1)
            return

        # Solid/Glow effect
        if self.previous_point is None:
            self.previous_point = point
            self.previous_midpoint = point
            cv2.circle(self.canvas, point, self.thickness // 2, active_color, -1)
            return

        midpoint = self._midpoint(self.previous_point, point)
        self._draw_quadratic_segment(
            self.previous_midpoint or self.previous_point,
            self.previous_point,
            midpoint,
            active_color,
        )
        self.previous_point = point
        self.previous_midpoint = midpoint

    def end_stroke(self) -> None:
        self.previous_point = None
        self.previous_midpoint = None

    def _draw_shape_on_canvas(
        self, canvas: np.ndarray, shape_type: str, start: Point, end: Point, color: Color, thickness: int
    ) -> None:
        if shape_type == "line":
            cv2.line(canvas, start, end, color, thickness, cv2.LINE_AA)
        elif shape_type == "rect":
            cv2.rectangle(canvas, start, end, color, thickness, cv2.LINE_AA)
        elif shape_type == "circle":
            radius = int(np.hypot(end[0] - start[0], end[1] - start[1]))
            cv2.circle(canvas, start, radius, color, thickness, cv2.LINE_AA)

    def commit_shape(self, shape_type: str, start: Point, end: Point, color: Color) -> None:
        self.save_state_to_undo()
        self._draw_shape_on_canvas(self.canvas, shape_type, start, end, color, self.thickness)
        self.previous_point = None
        self.previous_midpoint = None

    def render(self, frame: np.ndarray, preview_shape: tuple[str, Point, Point, Color] | None = None) -> np.ndarray:
        """Composite strokes and a blurred glow over the webcam frame."""
        self.resize_if_needed(frame.shape)

        canvas_to_render = self.canvas
        if preview_shape is not None:
            canvas_to_render = self.canvas.copy()
            shape_type, start, end, color = preview_shape
            self._draw_shape_on_canvas(canvas_to_render, shape_type, start, end, color, self.thickness)

        stroke_mask = cv2.cvtColor(canvas_to_render, cv2.COLOR_BGR2GRAY)
        _, stroke_mask = cv2.threshold(stroke_mask, 1, 255, cv2.THRESH_BINARY)

        glow = cv2.GaussianBlur(canvas_to_render, (0, 0), sigmaX=8, sigmaY=8)
        glow = cv2.addWeighted(glow, 1.25, canvas_to_render, 0.35, 0)

        output = cv2.addWeighted(frame, 1.0, glow, 0.75, 0)
        crisp_strokes = cv2.addWeighted(output, 0.35, canvas_to_render, 0.95, 0)
        output[stroke_mask > 0] = crisp_strokes[stroke_mask > 0]
        return output

    def _draw_quadratic_segment(self, start: Point, control: Point, end: Point, color: Color) -> None:
        points = self._quadratic_points(start, control, end)
        cv2.polylines(
            self.canvas,
            [np.array(points, dtype=np.int32)],
            isClosed=False,
            color=color,
            thickness=self.thickness,
            lineType=cv2.LINE_AA,
        )
        radius = max(1, self.thickness // 2)
        cv2.circle(self.canvas, start, radius, color, -1, cv2.LINE_AA)
        cv2.circle(self.canvas, end, radius, color, -1, cv2.LINE_AA)

    def _quadratic_points(self, start: Point, control: Point, end: Point) -> list[Point]:
        distance = int(
            np.hypot(end[0] - start[0], end[1] - start[1])
            + np.hypot(control[0] - start[0], control[1] - start[1])
        )
        steps = max(8, distance // 3)
        curve: list[Point] = []
        for t in np.linspace(0.0, 1.0, steps):
            x = (1 - t) ** 2 * start[0] + 2 * (1 - t) * t * control[0] + t**2 * end[0]
            y = (1 - t) ** 2 * start[1] + 2 * (1 - t) * t * control[1] + t**2 * end[1]
            curve.append((int(x), int(y)))
        return curve

    def _midpoint(self, first: Point, second: Point) -> Point:
        return ((first[0] + second[0]) // 2, (first[1] + second[1]) // 2)
