from __future__ import annotations

import argparse
import os
os.environ['GLOG_minloglevel'] = '3'
os.environ['absl_minloglevel'] = '3'

import time
from datetime import datetime

import cv2
import numpy as np

from color_picker import AirStrokeUI
from drawing_engine import DrawingEngine
from hand_tracking import HandTracker


WINDOW_NAME = "AI Air Drawing"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Real-time AI air drawing with MediaPipe hand tracking.")
    parser.add_argument("--camera", type=int, default=0, help="Webcam device index.")
    parser.add_argument("--width", type=int, default=1280, help="Requested camera width.")
    parser.add_argument("--height", type=int, default=720, help="Requested camera height.")
    parser.add_argument("--thickness", type=int, default=5, help="Initial stroke thickness in pixels.")
    return parser.parse_args()


def open_camera(camera_index: int, width: int, height: int) -> cv2.VideoCapture:
    backends = (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY)
    for backend in backends:
        capture = cv2.VideoCapture(camera_index, backend)
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if capture.isOpened():
            ok, _ = read_camera_frame(capture, attempts=20)
            if ok:
                return capture
        capture.release()

    raise RuntimeError(f"Could not open webcam at index {camera_index}.")


def read_camera_frame(capture: cv2.VideoCapture, attempts: int = 30):
    for _ in range(attempts):
        ok, frame = capture.read()
        if ok:
            return ok, frame
        time.sleep(0.08)
    return False, None


def smooth_cursor(raw_point: tuple[int, int] | None, previous_point: tuple[int, int] | None) -> tuple[int, int] | None:
    if raw_point is None:
        return None
    if previous_point is None:
        return raw_point

    distance = np.hypot(raw_point[0] - previous_point[0], raw_point[1] - previous_point[1])
    alpha = 0.22 if distance < 45 else 0.42 if distance < 110 else 0.68
    x = int(previous_point[0] + (raw_point[0] - previous_point[0]) * alpha)
    y = int(previous_point[1] + (raw_point[1] - previous_point[1]) * alpha)
    return (x, y)


def handle_key(key: int, engine: DrawingEngine, ui: AirStrokeUI) -> bool:
    if key in (27, ord("q"), ord("Q")):
        return False
    if key in (ord("+"), ord("=")):
        engine.set_thickness(engine.thickness + 1)
        ui.trigger_toast(f"Thickness: {engine.thickness}px")
    elif key in (ord("-"), ord("_")):
        engine.set_thickness(engine.thickness - 1)
        ui.trigger_toast(f"Thickness: {engine.thickness}px")
    elif key == ord("]"):
        engine.set_thickness(engine.thickness + 2)
        ui.trigger_toast(f"Thickness: {engine.thickness}px")
    elif key == ord("["):
        engine.set_thickness(engine.thickness - 2)
        ui.trigger_toast(f"Thickness: {engine.thickness}px")
    elif key == 26:  # Ctrl+Z (Undo)
        if engine.undo():
            ui.trigger_toast("Undo")
        else:
            ui.trigger_toast("Nothing to Undo")
    elif key == 25:  # Ctrl+Y (Redo)
        if engine.redo():
            ui.trigger_toast("Redo")
        else:
            ui.trigger_toast("Nothing to Redo")
    elif key in (ord("c"), ord("C")):
        engine.reset()
        ui.trigger_toast("Canvas Cleared")
    return True


def main() -> None:
    args = parse_args()
    capture = open_camera(args.camera, args.width, args.height)
    tracker = HandTracker()
    ui = AirStrokeUI()

    ok, frame = read_camera_frame(capture)
    if not ok:
        raise RuntimeError("Could not read from webcam.")

    frame = cv2.flip(frame, 1)
    engine = DrawingEngine(frame.shape, thickness=args.thickness)
    
    # State tracking
    fist_started_at: float | None = None
    draw_grace_until = 0.0
    smoothed_fingertip: tuple[int, int] | None = None
    
    shape_start_point: tuple[int, int] | None = None
    shape_current_point: tuple[int, int] | None = None
    was_drawing = False

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)

    try:
        while True:
            ok, frame = read_camera_frame(capture, attempts=3)
            if not ok:
                break

            frame = cv2.flip(frame, 1)
            hand_state, annotated_frame = tracker.process(frame)
            fingertip = hand_state.index_tip if hand_state else None
            smoothed_fingertip = smooth_cursor(fingertip, smoothed_fingertip)
            gesture = hand_state.gesture if hand_state else "none"

            # 1. Update Hover selection engine if pointer/pause gesture is active
            clicked_btn = None
            if hand_state and hand_state.is_pointer_gesture:
                clicked_btn = ui.update_from_fingertip(smoothed_fingertip, frame.shape, engine.set_thickness)
            else:
                ui.update_from_fingertip(None, frame.shape, engine.set_thickness)

            if clicked_btn:
                btn_name = clicked_btn["name"]
                btn_type = clicked_btn["type"]

                if btn_type == "tool":
                    # Handle switching eraser vs draw colors backup/restore
                    if btn_name == "eraser":
                        if ui.active_tool != "eraser":
                            ui.saved_color = ui.active_color
                            ui.is_rainbow_saved = ui.is_rainbow_active
                        ui.active_color = (0, 0, 0)
                        ui.is_rainbow_active = False
                        engine.set_brush_style("solid")
                    else:
                        if ui.active_tool == "eraser":
                            ui.active_color = ui.saved_color
                            ui.is_rainbow_active = ui.is_rainbow_saved

                        if btn_name in ("pencil", "rainbow", "spray"):
                            engine.set_brush_style(btn_name)
                        else:
                            engine.set_brush_style("solid")  # solid for shapes preview

                    ui.active_tool = btn_name
                    ui.trigger_toast(f"Tool: {btn_name.upper()}")

                elif btn_type == "color":
                    color_val = clicked_btn["color_value"]
                    if color_val == "rainbow":
                        ui.is_rainbow_active = True
                        if ui.active_tool == "eraser":
                            ui.active_tool = "pencil"
                        ui.active_tool = "rainbow"
                        engine.set_brush_style("rainbow")
                        ui.trigger_toast("Rainbow Active")
                    else:
                        ui.active_color = color_val
                        ui.is_rainbow_active = False
                        if ui.active_tool == "eraser":
                            ui.active_tool = "pencil"
                            engine.set_brush_style("solid")
                        elif ui.active_tool == "rainbow":
                            ui.active_tool = "pencil"
                            engine.set_brush_style("solid")
                        ui.trigger_toast("Color Selected")

                elif btn_type == "action":
                    if btn_name == "undo":
                        if engine.undo():
                            ui.trigger_toast("Undo")
                        else:
                            ui.trigger_toast("Nothing to Undo")
                    elif btn_name == "redo":
                        if engine.redo():
                            ui.trigger_toast("Redo")
                        else:
                            ui.trigger_toast("Nothing to Redo")
                    elif btn_name == "clear":
                        engine.reset()
                        ui.trigger_toast("Canvas Cleared")
                    elif btn_name == "save":
                        ui.trigger_flash()
                        # Save only the canvas drawing (with neon glow on a black background)
                        os.makedirs("saved_drawings", exist_ok=True)
                        filename = f"saved_drawings/drawing_{int(time.time())}.png"
                        black_canvas = np.zeros_like(annotated_frame)
                        composite = engine.render(black_canvas)
                        cv2.imwrite(filename, composite)
                        ui.trigger_toast("Image Saved!")

            now = time.monotonic()

            # 2. Fist gesture holds 1.5 seconds to auto-clear canvas
            clear_progress = 0.0
            if hand_state and hand_state.is_fist:
                if fist_started_at is None:
                    fist_started_at = now
                clear_progress = (now - fist_started_at) / 1.5
                engine.end_stroke()
                if clear_progress >= 1.0:
                    engine.reset()
                    ui.trigger_toast("Canvas Cleared")
                    fist_started_at = None
                    clear_progress = 0.0
            else:
                fist_started_at = None

            # 3. Handle drawing/shapes state machines
            if hand_state and hand_state.is_draw_gesture:
                draw_grace_until = now + 0.18

            can_continue_stroke = hand_state is not None and now <= draw_grace_until
            if gesture in ("pointer", "pause"):
                can_continue_stroke = False  # Disable drawing during UI navigation

            if ui.active_tool in ("line", "rect", "circle"):
                # Shapes Mode
                if can_continue_stroke:
                    if shape_start_point is None:
                        shape_start_point = smoothed_fingertip or hand_state.index_tip
                    shape_current_point = smoothed_fingertip or hand_state.index_tip
                else:
                    # Commit shape on release
                    if shape_start_point is not None and shape_current_point is not None:
                        dist = np.hypot(
                            shape_start_point[0] - shape_current_point[0],
                            shape_start_point[1] - shape_current_point[1],
                        )
                        if dist > 5:
                            engine.commit_shape(
                                ui.active_tool, shape_start_point, shape_current_point, ui.active_color
                            )
                            ui.trigger_toast(f"{ui.active_tool.capitalize()} Drawn")
                    shape_start_point = None
                    shape_current_point = None
            else:
                # Pencil, Rainbow, Spray, Eraser continuous drawing modes
                if can_continue_stroke:
                    if not was_drawing:
                        engine.save_state_to_undo()
                        was_drawing = True
                    engine.start_or_continue_stroke(
                        smoothed_fingertip or hand_state.index_tip, ui.active_color
                    )
                else:
                    engine.end_stroke()
                    was_drawing = False

            # 4. Composite drawing layer onto the camera frame
            preview_shape = None
            if shape_start_point is not None and shape_current_point is not None:
                preview_shape = (ui.active_tool, shape_start_point, shape_current_point, ui.active_color)

            output = engine.render(annotated_frame, preview_shape=preview_shape)

            # 5. Composite UI panels and cursor overlays on a display copy
            display_frame = output.copy()
            display_frame = ui.render(display_frame, smoothed_fingertip, gesture, engine.thickness)
            display_frame = ui.draw_cursor(display_frame, smoothed_fingertip, gesture, engine.thickness)
            ui.draw_clear_progress(display_frame, clear_progress)

            # 6. Render final window frame
            cv2.imshow(WINDOW_NAME, display_frame)
            if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                break

            key = cv2.waitKeyEx(1) & 0xFF
            if not handle_key(key, engine, ui):
                break
    finally:
        tracker.close()
        capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
