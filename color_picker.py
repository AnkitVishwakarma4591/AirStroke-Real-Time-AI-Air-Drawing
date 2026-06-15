from __future__ import annotations

import colorsys
import time
from typing import Optional, Tuple

import cv2
import numpy as np

Point = Tuple[int, int]
Color = Tuple[int, int, int]  # BGR


class AirStrokeUI:
    """Stunning glassmorphic dark HUD and interface manager for AirStroke."""

    PRESET_COLORS: tuple[Color, ...] = (
        (12, 232, 232),   # yellow
        (30, 188, 188),   # lime
        (35, 178, 245),   # orange
        (0, 160, 255),    # amber
        (120, 210, 105),  # green
        (190, 200, 65),   # teal
        (175, 135, 65),   # sky
        (230, 120, 80),   # blue
        (205, 95, 105),   # indigo
        (210, 75, 160),   # purple
        (165, 65, 200),   # pink
        (70, 80, 210),    # coral
    )

    def __init__(self) -> None:
        self.active_tool = "pencil"
        self.active_color: Color = (210, 75, 160)  # Default purple/pink coral
        self.is_rainbow_active = False
        self.saved_color: Color = (210, 75, 160)
        self.is_rainbow_saved = False


        # Palette colors: 12 presets + white + rainbow option
        self.colors = list(self.PRESET_COLORS) + [(255, 255, 255), "rainbow"]

        # Hover-to-Select Engine
        self.hover_button: Optional[dict] = None
        self.hover_start_time: Optional[float] = None
        self.click_cooldown_until = 0.0

        # Notifications & Shutter Effects
        self.toast_message: Optional[str] = None
        self.toast_start_time: Optional[float] = None
        self.flash_start_time: Optional[float] = None

    def get_layout(self, width: int, height: int) -> dict[str, tuple[int, int, int, int]]:
        # Top Menu: 660px wide, centered
        menu_w = 660
        menu_h = 60
        menu_x0 = (width - menu_w) // 2
        menu_y0 = 15

        # Right Panel: 76px wide
        panel_w = 76
        panel_h = 560
        panel_x0 = width - 15 - panel_w
        panel_y0 = 100

        return {
            "menu_rect": (menu_x0, menu_y0, menu_x0 + menu_w, menu_y0 + menu_h),
            "panel_rect": (panel_x0, panel_y0, panel_x0 + panel_w, panel_y0 + panel_h),
        }

    def get_buttons(self, width: int, height: int) -> list[dict]:
        layout = self.get_layout(width, height)
        menu_x0, menu_y0, _, _ = layout["menu_rect"]

        btn_w, btn_h = 44, 44
        btn_y = menu_y0 + 8
        gap = 14
        start_x = menu_x0 + 18

        buttons = []
        top_tools = [
            ("pencil", "tool"),
            ("rainbow", "tool"),
            ("spray", "tool"),
            ("eraser", "tool"),
            ("line", "tool"),
            ("rect", "tool"),
            ("circle", "tool"),
            ("undo", "action"),
            ("redo", "action"),
            ("clear", "action"),
            ("save", "action"),
        ]

        # Populate top menu buttons
        for idx, (name, btype) in enumerate(top_tools):
            bx = start_x + idx * (btn_w + gap)
            buttons.append(
                {"name": name, "type": btype, "rect": (bx, btn_y, bx + btn_w, btn_y + btn_h)}
            )

        # Populate vertical side panel swatches
        panel_x0, panel_y0, _, _ = layout["panel_rect"]
        color_size = 24
        color_gap_x = 10
        color_gap_y = 14
        color_start_x = panel_x0 + 9
        color_start_y = panel_y0 + 20

        for idx, color_val in enumerate(self.colors):
            row, col = divmod(idx, 2)
            cx = color_start_x + col * (color_size + color_gap_x) + color_size // 2
            cy = color_start_y + row * (color_size + color_gap_y) + color_size // 2
            buttons.append(
                {
                    "name": f"color_{idx}",
                    "type": "color",
                    "color_value": color_val,
                    "rect": (
                        cx - color_size // 2 - 4,
                        cy - color_size // 2 - 4,
                        cx + color_size // 2 + 4,
                        cy + color_size // 2 + 4,
                    ),
                }
            )

        # Add thickness slider
        slider_y0 = panel_y0 + 340
        slider_y1 = panel_y0 + 520
        slider_x0 = panel_x0 + 15
        slider_x1 = panel_x0 + 61
        buttons.append(
            {"name": "slider", "type": "slider", "rect": (slider_x0, slider_y0, slider_x1, slider_y1)}
        )

        return buttons

    def trigger_toast(self, message: str) -> None:
        self.toast_message = message
        self.toast_start_time = time.monotonic()

    def trigger_flash(self) -> None:
        self.flash_start_time = time.monotonic()

    def update_from_fingertip(
        self, fingertip: Optional[Point], frame_shape: tuple[int, int, int], set_thickness_cb
    ) -> Optional[dict]:
        if fingertip is None:
            self.hover_button = None
            self.hover_start_time = None
            return None

        height, width = frame_shape[:2]
        buttons = self.get_buttons(width, height)
        now = time.monotonic()

        # Prevent double clicks immediately after trigger
        if now < self.click_cooldown_until:
            return None

        for btn in buttons:
            x0, y0, x1, y1 = btn["rect"]
            if x0 <= fingertip[0] <= x1 and y0 <= fingertip[1] <= y1:
                # Handle thickness slider continuously without delay
                if btn["type"] == "slider":
                    self.hover_button = None
                    self.hover_start_time = None
                    pct = (y1 - fingertip[1]) / (y1 - y0)
                    pct = max(0.0, min(1.0, pct))
                    new_thickness = int(1 + pct * 39)
                    set_thickness_cb(new_thickness)
                    return None

                # Handle normal hover button
                if self.hover_button and self.hover_button["name"] == btn["name"]:
                    elapsed = now - (self.hover_start_time or now)
                    if elapsed >= 0.8:
                        self.hover_button = None
                        self.hover_start_time = None
                        self.click_cooldown_until = now + 0.5
                        return btn
                else:
                    self.hover_button = btn
                    self.hover_start_time = now
                return None

        # Cursor is not hovering over any buttons
        self.hover_button = None
        self.hover_start_time = None
        return None

    def render(self, frame: np.ndarray, fingertip: Optional[Point], gesture: str, thickness: int) -> np.ndarray:
        height, width = frame.shape[:2]
        layout = self.get_layout(width, height)

        # 1. Draw Glassmorphic Top Menu Bar
        menu_x0, menu_y0, menu_x1, menu_y1 = layout["menu_rect"]
        self._draw_glass_panel(frame, (menu_x0, menu_y0), (menu_x1, menu_y1))

        # 2. Draw Glassmorphic Right Panel
        panel_x0, panel_y0, panel_x1, panel_y1 = layout["panel_rect"]
        self._draw_glass_panel(frame, (panel_x0, panel_y0), (panel_x1, panel_y1))

        # 3. Draw All Buttons
        buttons = self.get_buttons(width, height)
        for btn in buttons:
            x0, y0, x1, y1 = btn["rect"]
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

            is_hovered = self.hover_button and self.hover_button["name"] == btn["name"]

            if btn["type"] == "tool":
                is_active = self.active_tool == btn["name"]
                # Selected or hovered backing
                if is_hovered:
                    self._draw_rounded_rect(frame, (x0, y0), (x1, y1), (255, 255, 255), -1, 8, 0.3)
                elif is_active:
                    self._draw_rounded_rect(frame, (x0, y0), (x1, y1), self.active_color, -1, 8, 0.25)
                # Outer border
                border_color = self.active_color if (is_active or is_hovered) else (255, 255, 255)
                border_alpha = 0.8 if (is_active or is_hovered) else 0.15
                self._draw_rounded_rect(frame, (x0, y0), (x1, y1), border_color, 1, 8, border_alpha)
                # Vector Icon
                self._draw_button_icon(frame, (cx, cy), btn["name"], self.active_color, is_active or is_hovered)

            elif btn["type"] == "action":
                if is_hovered:
                    self._draw_rounded_rect(frame, (x0, y0), (x1, y1), (255, 255, 255), -1, 8, 0.3)
                self._draw_rounded_rect(frame, (x0, y0), (x1, y1), (255, 255, 255), 1, 8, 0.6 if is_hovered else 0.15)
                self._draw_button_icon(frame, (cx, cy), btn["name"], self.active_color, is_hovered)

            elif btn["type"] == "color":
                val = btn["color_value"]
                # Background circle
                cv2.circle(frame, (cx, cy), 13, (20, 20, 25), -1, cv2.LINE_AA)
                cv2.circle(frame, (cx, cy), 13, (255, 255, 255), 1, cv2.LINE_AA)

                # Color filling
                if val == "rainbow":
                    self._draw_rainbow_swatch(frame, (cx, cy), 10)
                else:
                    cv2.circle(frame, (cx, cy), 10, val, -1, cv2.LINE_AA)

                # Selection indicator ring
                is_selected = (val == "rainbow" and self.is_rainbow_active) or (
                    val != "rainbow" and not self.is_rainbow_active and self._colors_match(val, self.active_color)
                )

                if is_selected:
                    cv2.circle(frame, (cx, cy), 15, self.active_color if val != "rainbow" else (255, 255, 255), 2, cv2.LINE_AA)
                elif is_hovered:
                    cv2.circle(frame, (cx, cy), 15, (250, 250, 255), 1, cv2.LINE_AA)

            elif btn["type"] == "slider":
                self._draw_slider(frame, btn["rect"], thickness)

        # 4. Draw Screen flash, status, and toast overlay
        self._draw_flash(frame)
        self._draw_status_bar(frame, gesture, thickness)
        self._draw_toast(frame)

        return frame

    def draw_cursor(self, frame: np.ndarray, point: Optional[Point], gesture: str, thickness: int) -> np.ndarray:
        if point is None:
            return frame

        cx, cy = point

        # Pointer/UI selection cursor
        if gesture in ("pointer", "pause"):
            cv2.circle(frame, (cx, cy), 8, (255, 255, 255), 1, cv2.LINE_AA)
            cv2.circle(frame, (cx, cy), 3, self.active_color, -1, cv2.LINE_AA)

            cv2.line(frame, (cx - 14, cy), (cx - 8, cy), (255, 255, 255), 1, cv2.LINE_AA)
            cv2.line(frame, (cx + 8, cy), (cx + 14, cy), (255, 255, 255), 1, cv2.LINE_AA)
            cv2.line(frame, (cx, cy - 14), (cx, cy - 8), (255, 255, 255), 1, cv2.LINE_AA)
            cv2.line(frame, (cx, cy + 8), (cx, cy + 14), (255, 255, 255), 1, cv2.LINE_AA)

            if self.hover_button and self.hover_start_time:
                elapsed = time.monotonic() - self.hover_start_time
                progress = min(1.0, elapsed / 0.8)
                angle = int(progress * 360)
                cv2.circle(frame, (cx, cy), 16, (100, 100, 105), 1, cv2.LINE_AA)
                cv2.ellipse(frame, (cx, cy), (16, 16), -90, 0, angle, self.active_color, 2, cv2.LINE_AA)

        # Drawing cursor
        elif gesture == "draw":
            rad = max(4, thickness // 2)
            if self.active_tool == "eraser":
                cv2.circle(frame, (cx, cy), rad, (255, 255, 255), 1, cv2.LINE_AA)
                cv2.circle(frame, (cx, cy), rad + 1, (100, 100, 255), 1, cv2.LINE_AA)
            elif self.active_tool in ("line", "rect", "circle"):
                cv2.line(frame, (cx - 10, cy), (cx + 10, cy), (255, 255, 255), 1, cv2.LINE_AA)
                cv2.line(frame, (cx, cy - 10), (cx, cy + 10), (255, 255, 255), 1, cv2.LINE_AA)
                cv2.circle(frame, (cx, cy), rad, self.active_color, 1, cv2.LINE_AA)
            else:
                cv2.circle(frame, (cx, cy), 2, self.active_color, -1, cv2.LINE_AA)
                cv2.circle(frame, (cx, cy), rad, (255, 255, 255), 1, cv2.LINE_AA)

        # Idle cursor
        else:
            cv2.circle(frame, (cx, cy), 4, (255, 255, 255), 1, cv2.LINE_AA)
            cv2.circle(frame, (cx, cy), 2, self.active_color, -1, cv2.LINE_AA)

        return frame

    def draw_clear_progress(self, img: np.ndarray, progress: float) -> None:
        if progress <= 0:
            return

        height, width = img.shape[:2]
        cx, cy = width // 2, height // 2

        # Draw a semi-transparent dark circle backing
        cv2.circle(img, (cx, cy), 55, (20, 20, 25), -1, cv2.LINE_AA)
        cv2.circle(img, (cx, cy), 55, (255, 255, 255), 1, cv2.LINE_AA)

        # Radial progress ring
        angle = int(min(1.0, progress) * 360)
        cv2.ellipse(img, (cx, cy), (45, 45), -90, 0, angle, (0, 100, 255), 4, cv2.LINE_AA)

        # Text inside progress ring
        font = cv2.FONT_HERSHEY_SIMPLEX
        text = "CLEARING"
        (tw, th), _ = cv2.getTextSize(text, font, 0.4, 1)
        cv2.putText(img, text, (cx - tw // 2, cy + th // 2), font, 0.4, (255, 255, 255), 1, cv2.LINE_AA)

    def _draw_rounded_rect(
        self, img: np.ndarray, top_left: Point, bottom_right: Point, color: Color, thickness: int = -1, radius: int = 12, alpha: float = 1.0
    ) -> None:
        x0, y0 = top_left
        x1, y1 = bottom_right

        overlay = img.copy()
        if thickness == -1:
            cv2.rectangle(overlay, (x0 + radius, y0), (x1 - radius, y1), color, -1)
            cv2.rectangle(overlay, (x0, y0 + radius), (x1, y1 - radius), color, -1)
            cv2.circle(overlay, (x0 + radius, y0 + radius), radius, color, -1, cv2.LINE_AA)
            cv2.circle(overlay, (x1 - radius, y0 + radius), radius, color, -1, cv2.LINE_AA)
            cv2.circle(overlay, (x0 + radius, y1 - radius), radius, color, -1, cv2.LINE_AA)
            cv2.circle(overlay, (x1 - radius, y1 - radius), radius, color, -1, cv2.LINE_AA)
        else:
            cv2.line(overlay, (x0 + radius, y0), (x1 - radius, y0), color, thickness, cv2.LINE_AA)
            cv2.line(overlay, (x0 + radius, y1), (x1 - radius, y1), color, thickness, cv2.LINE_AA)
            cv2.line(overlay, (x0, y0 + radius), (x0, y1 - radius), color, thickness, cv2.LINE_AA)
            cv2.line(overlay, (x1, y0 + radius), (x1, y1 - radius), color, thickness, cv2.LINE_AA)
            cv2.ellipse(overlay, (x0 + radius, y0 + radius), (radius, radius), 180, 0, 90, color, thickness, cv2.LINE_AA)
            cv2.ellipse(overlay, (x1 - radius, y0 + radius), (radius, radius), 270, 0, 90, color, thickness, cv2.LINE_AA)
            cv2.ellipse(overlay, (x1 - radius, y1 - radius), (radius, radius), 0, 0, 90, color, thickness, cv2.LINE_AA)
            cv2.ellipse(overlay, (x0 + radius, y1 - radius), (radius, radius), 90, 0, 90, color, thickness, cv2.LINE_AA)

        cv2.addWeighted(overlay, alpha, img, 1.0 - alpha, 0, dst=img)

    def _draw_glass_panel(self, img: np.ndarray, top_left: Point, bottom_right: Point, border_color: Color = (255, 255, 255), radius: int = 15) -> None:
        shadow_offset = 4
        sh_x0, sh_y0 = top_left[0] + shadow_offset, top_left[1] + shadow_offset
        sh_x1, sh_y1 = bottom_right[0] + shadow_offset, bottom_right[1] + shadow_offset
        self._draw_rounded_rect(img, (sh_x0, sh_y0), (sh_x1, sh_y1), (10, 10, 12), thickness=-1, radius=radius, alpha=0.15)
        self._draw_rounded_rect(img, top_left, bottom_right, (18, 18, 22), thickness=-1, radius=radius, alpha=0.75)
        self._draw_rounded_rect(img, top_left, bottom_right, border_color, thickness=1, radius=radius, alpha=0.25)

    def _draw_button_icon(self, img: np.ndarray, center: Point, name: str, active_color: Color, is_active_or_hovered: bool) -> None:
        cx, cy = center
        color = active_color if is_active_or_hovered else (220, 220, 225)

        if name == "pencil":
            cv2.line(img, (cx - 7, cy + 7), (cx + 5, cy - 5), color, 2, cv2.LINE_AA)
            cv2.circle(img, (cx + 6, cy - 6), 2, color, -1, cv2.LINE_AA)
        elif name == "rainbow":
            cv2.ellipse(img, (cx, cy + 5), (9, 9), 0, 180, 360, (255, 100, 50), 2, cv2.LINE_AA)
            cv2.ellipse(img, (cx, cy + 5), (6, 6), 0, 180, 360, (50, 200, 50), 2, cv2.LINE_AA)
            cv2.ellipse(img, (cx, cy + 5), (3, 3), 0, 180, 360, (50, 50, 255), 2, cv2.LINE_AA)
        elif name == "spray":
            dots = [(-5, -5), (0, -7), (5, -4), (-2, 0), (3, 3), (-4, 6), (1, 7)]
            for dx, dy in dots:
                cv2.circle(img, (cx + dx, cy + dy), 1, color, -1, cv2.LINE_AA)
        elif name == "eraser":
            pts = np.array([[cx - 7, cy + 2], [cx - 2, cy - 7], [cx + 7, cy - 2], [cx + 2, cy + 7]], dtype=np.int32)
            cv2.polylines(img, [pts], True, color, 2, cv2.LINE_AA)
            cv2.line(img, (cx - 2, cy + 3), (cx + 3, cy - 2), color, 1, cv2.LINE_AA)
        elif name == "line":
            cv2.line(img, (cx - 8, cy + 8), (cx + 8, cy - 8), color, 2, cv2.LINE_AA)
            cv2.circle(img, (cx - 8, cy + 8), 2, color, -1, cv2.LINE_AA)
            cv2.circle(img, (cx + 8, cy - 8), 2, color, -1, cv2.LINE_AA)
        elif name == "rect":
            cv2.rectangle(img, (cx - 8, cy - 6), (cx + 8, cy + 6), color, 2, cv2.LINE_AA)
        elif name == "circle":
            cv2.circle(img, (cx, cy), 8, color, 2, cv2.LINE_AA)
        elif name == "undo":
            cv2.ellipse(img, (cx + 2, cy), (7, 7), 0, 45, 315, color, 2, cv2.LINE_AA)
            cv2.line(img, (cx - 3, cy - 5), (cx - 3, cy - 1), color, 2, cv2.LINE_AA)
            cv2.line(img, (cx - 3, cy - 1), (cx + 1, cy - 1), color, 2, cv2.LINE_AA)
        elif name == "redo":
            cv2.ellipse(img, (cx - 2, cy), (7, 7), 0, -135, 135, color, 2, cv2.LINE_AA)
            cv2.line(img, (cx + 3, cy - 5), (cx + 3, cy - 1), color, 2, cv2.LINE_AA)
            cv2.line(img, (cx + 3, cy - 1), (cx - 1, cy - 1), color, 2, cv2.LINE_AA)
        elif name == "clear":
            cv2.line(img, (cx - 7, cy - 7), (cx + 7, cy + 7), color, 2, cv2.LINE_AA)
            cv2.line(img, (cx + 7, cy - 7), (cx - 7, cy + 7), color, 2, cv2.LINE_AA)
        elif name == "save":
            cv2.line(img, (cx, cy - 7), (cx, cy + 3), color, 2, cv2.LINE_AA)
            cv2.line(img, (cx - 4, cy - 1), (cx, cy + 3), color, 2, cv2.LINE_AA)
            cv2.line(img, (cx + 4, cy - 1), (cx, cy + 3), color, 2, cv2.LINE_AA)
            cv2.line(img, (cx - 7, cy + 7), (cx + 7, cy + 7), color, 2, cv2.LINE_AA)

    def _draw_rainbow_swatch(self, img: np.ndarray, center: Point, radius: int) -> None:
        cx, cy = center
        r = radius
        cv2.ellipse(img, (cx, cy), (r, r), 0, 0, 90, (255, 100, 50), -1, cv2.LINE_AA)
        cv2.ellipse(img, (cx, cy), (r, r), 0, 90, 180, (50, 200, 50), -1, cv2.LINE_AA)
        cv2.ellipse(img, (cx, cy), (r, r), 0, 180, 270, (10, 220, 240), -1, cv2.LINE_AA)
        cv2.ellipse(img, (cx, cy), (r, r), 0, 270, 360, (50, 50, 255), -1, cv2.LINE_AA)

    def _draw_slider(self, img: np.ndarray, rect: tuple[int, int, int, int], thickness: int) -> None:
        x0, y0, x1, y1 = rect
        cx = (x0 + x1) // 2

        pts = np.array([
            [cx - 2, y1],
            [cx + 2, y1],
            [cx + 7, y0],
            [cx - 7, y0]
        ], dtype=np.int32)
        cv2.fillConvexPoly(img, pts, (70, 70, 75))
        cv2.polylines(img, [pts], True, (150, 150, 155), 1, cv2.LINE_AA)

        pct = (thickness - 1) / 39.0
        iy = int(y1 - pct * (y1 - y0))

        cv2.circle(img, (cx, iy), 8, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(img, (cx, iy), 6, self.active_color, -1, cv2.LINE_AA)

    def _draw_flash(self, img: np.ndarray) -> None:
        if self.flash_start_time is None:
            return

        elapsed = time.monotonic() - self.flash_start_time
        if elapsed < 0.35:
            flash_intensity = 1.0 - (elapsed / 0.35)
            white_frame = np.ones_like(img) * 255
            cv2.addWeighted(img, 1.0 - flash_intensity, white_frame, flash_intensity, 0, dst=img)
        else:
            self.flash_start_time = None

    def _draw_status_bar(self, img: np.ndarray, gesture: str, thickness: int) -> None:
        height, width = img.shape[:2]

        status_w = 420
        status_h = 32
        x0 = (width - status_w) // 2
        y0 = height - 44
        x1 = x0 + status_w
        y1 = y0 + status_h

        self._draw_rounded_rect(img, (x0, y0), (x1, y1), (20, 20, 25), thickness=-1, radius=8, alpha=0.75)
        self._draw_rounded_rect(img, (x0, y0), (x1, y1), (255, 255, 255), thickness=1, radius=8, alpha=0.2)

        status_text = f"Tool: {self.active_tool.upper()}  |  Brush: {thickness}px  |  Gesture: {gesture.upper()}"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.42
        (tw, th), _ = cv2.getTextSize(status_text, font, font_scale, 1)
        tx = x0 + (status_w - tw) // 2
        ty = y0 + (status_h + th) // 2 - 1
        cv2.putText(img, status_text, (tx, ty), font, font_scale, (220, 220, 225), 1, cv2.LINE_AA)

    def _draw_toast(self, img: np.ndarray) -> None:
        if self.toast_message is None or self.toast_start_time is None:
            return

        elapsed = time.monotonic() - self.toast_start_time
        if elapsed >= 2.0:
            self.toast_message = None
            self.toast_start_time = None
            return

        if elapsed < 0.3:
            alpha = elapsed / 0.3
        elif elapsed > 1.7:
            alpha = (2.0 - elapsed) / 0.3
        else:
            alpha = 1.0

        height, width = img.shape[:2]
        text = self.toast_message
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.55
        text_thickness = 1
        (tw, th), _ = cv2.getTextSize(text, font, font_scale, text_thickness)

        tx = (width - tw) // 2
        ty = height - 90

        bx0 = tx - 20
        by0 = ty - th - 12
        bx1 = tx + tw + 20
        by1 = ty + 10

        self._draw_rounded_rect(img, (bx0, by0), (bx1, by1), (25, 25, 30), thickness=-1, radius=10, alpha=0.85 * alpha)
        self._draw_rounded_rect(img, (bx0, by0), (bx1, by1), self.active_color, thickness=1, radius=10, alpha=0.4 * alpha)

        text_layer = img.copy()
        cv2.putText(text_layer, text, (tx, ty), font, font_scale, (255, 255, 255), text_thickness, cv2.LINE_AA)
        cv2.addWeighted(text_layer, alpha, img, 1.0 - alpha, 0, dst=img)

    def _colors_match(self, c1: Color, c2: Color) -> bool:
        return abs(c1[0] - c2[0]) < 2 and abs(c1[1] - c2[1]) < 2 and abs(c1[2] - c2[2]) < 2
