# AirStroke: Real-Time AI Air Drawing

AirStroke is a real-time, AI-powered air drawing application that utilizes MediaPipe hand tracking and OpenCV to let you draw on your screen using simple hand gestures in front of your webcam. It features a premium, glassmorphic dark HUD overlay with interactive hover selection, custom brush styles, and a neon glow effect.

---

## ✨ Key Features

*   **Gesture-Controlled Drawing**: Draw naturally in the air.
*   **MediaPipe Hand Tracking**: High-accuracy, low-latency hand landmark detection.
*   **Glassmorphic Dark HUD**: A futuristic, semi-transparent user interface overlaid directly on your camera feed.
*   **Hover-to-Select Engine**: Interact with the UI panels by hovering your finger over buttons (no mouse needed).
*   **Dynamic Brush Styles**:
    *   `Pencil`: Solid crisp lines.
    *   `Rainbow`: Dynamic hue-shifting brush.
    *   `Spray`: Spray-can particle effect.
    *   `Eraser`: Clear specific parts of your drawing.
*   **Interactive Shapes Mode**: Support for drawing geometric shapes like lines, rectangles, and circles with real-time feedback.
*   **Hand-Gesture Canvas Reset**: Clear the entire canvas instantly by holding a fist for 1.5 seconds.
*   **Thickness Slider**: Smooth vertical slider to dynamically change the brush thickness.
*   **Undo & Redo System**: Easily undo (`Ctrl+Z`) or redo (`Ctrl+Y`) the last 20 drawing strokes.
*   **Save Drawings**: Instantly capture and save your canvas creations directly to the `saved_drawings/` folder.

---

## 🖐️ Gesture Control Guide

To interact with AirStroke, use the following hand gestures in front of your webcam:

| Gesture | Fingers Position | Action in App |
| :--- | :--- | :--- |
| **Draw** | Only Index finger extended. | Draws lines on the screen using the active tool/color. |
| **Pointer / Navigate** | Index and Middle fingers extended. | Activates the cursor to select buttons or adjust the thickness slider. |
| **Pause UI** | All fingers extended/open. | Hover cursor remains active but drawing/actions are paused. |
| **Fist (Hold 1.5s)** | All fingers closed. | Triggers a visual progress ring and clears the canvas. |

---

## ⌨️ Keyboard Shortcuts

*   `Esc` or `Q`: Quit the application.
*   `+` or `=`: Increase brush thickness by 1px.
*   `-` or `_`: Decrease brush thickness by 1px.
*   `]` / `[`: Increase / decrease brush thickness by 2px.
*   `Ctrl + Z`: Undo.
*   `Ctrl + Y`: Redo.
*   `C` / `c`: Clear the canvas.

---

## 🚀 Installation & Setup

### Prerequisites
Make sure you have Python 3.12 (or higher) installed on your system.

### 1. Clone or Download the Project
Extract the files into a directory of your choice.

### 2. Install Dependencies
Install the required packages using pip:
```bash
pip install -r requirements.txt
```

### 3. Run the Application
Start the application from your terminal:
```bash
python main.py
```

*Note: On the first launch, the application will automatically download the required MediaPipe `hand_landmarker.task` model file (~7.8MB).*

---

## ⚙️ Command Line Arguments

You can customize the webcam device index and screen resolution using parameters:
```bash
python main.py --camera 0 --width 1280 --height 720 --thickness 5
```

*   `--camera`: Webcam device index (default: `0`). If you have multiple cameras, try `1`, `2`, etc.
*   `--width`: Requested camera width resolution (default: `1280`).
*   `--height`: Requested camera height resolution (default: `720`).
*   `--thickness`: Initial brush stroke thickness in pixels (default: `5`).

---

## 📂 Project Structure

```
airstroke-main/
│
├── main.py                # Main application entry point & execution loop
├── color_picker.py        # Glassmorphic HUD overlay and hover selection engine
├── drawing_engine.py      # Canvas state, brush physics, shapes and neon rendering
├── hand_tracking.py       # Wrapper for MediaPipe Hand Landmarker and gesture classification
├── requirements.txt       # Project python package dependencies
├── .gitignore             # Git ignore file configurations
└── hand_landmarker.task   # MediaPipe pretrained machine learning model
```
