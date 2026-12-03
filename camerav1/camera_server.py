from flask import Flask, Response, jsonify
from pygrabber.dshow_graph import FilterGraph
import cv2
import threading
import time

app = Flask(__name__)

# USB camera settings
# Put part of your USB camera's name here (see the list printed at startup).
# Leave empty "" to auto-pick the first camera that isn't the laptop's built-in one.
CAMERA_NAME = ""

# Words that usually appear in a laptop's built-in camera name
BUILT_IN_KEYWORDS = ["integrated", "built-in", "hd webcam", "hp truevision", "facetime", "ir camera"]

CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
JPEG_QUALITY = 80

camera = None
camera_index = None
camera_label = None
camera_lock = threading.Lock()


def find_usb_camera_index():
    """Return (index, name) of the USB camera, chosen by device name."""
    devices = FilterGraph().get_input_devices()

    print("Cameras found:")
    for i, name in enumerate(devices):
        print(f"  [{i}] {name}")

    if not devices:
        return None, None

    # 1. If a name is set, use the camera whose name contains it
    if CAMERA_NAME:
        for i, name in enumerate(devices):
            if CAMERA_NAME.lower() in name.lower():
                return i, name
        print(f"No camera name contains '{CAMERA_NAME}'.")
        return None, None

    # 2. Otherwise, pick the first camera that doesn't look built-in
    for i, name in enumerate(devices):
        if not any(word in name.lower() for word in BUILT_IN_KEYWORDS):
            return i, name

    return None, None


def open_camera():
    """Open the USB camera using DirectShow (index matches pygrabber's list)."""
    global camera, camera_index, camera_label

    index, name = find_usb_camera_index()

    if index is None:
        print("ERROR: USB camera not found.")
        print("Set CAMERA_NAME to part of your USB camera's name from the list above.")
        return False

    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)

    if cap.isOpened():
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

        success, frame = cap.read()

        if success and frame is not None:
            camera = cap
            camera_index = index
            camera_label = name
            print(f"Opened USB camera: [{index}] {name}")
            return True

    cap.release()
    print(f"ERROR: Found '{name}' but could not read from it.")
    print("Close other apps that may be using the camera.")
    return False


def get_frame_jpeg():
    """Read one camera frame and encode it as JPEG."""
    if camera is None:
        return None

    with camera_lock:
        if not camera.isOpened():
            return None

        success, frame = camera.read()

        if not success or frame is None:
            return None

        success, buffer = cv2.imencode(
            ".jpg",
            frame,
            [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
        )

        if not success:
            return None

        return buffer.tobytes()


def generate_video():
    """Continuously send JPEG frames as an MJPEG stream."""
    while True:
        frame = get_frame_jpeg()

        if frame is None:
            time.sleep(0.1)
            continue

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n"
            b"Content-Length: " + str(len(frame)).encode() + b"\r\n\r\n"
            + frame + b"\r\n"
        )

        time.sleep(0.03)


@app.route("/")
def home():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>USB Camera 1</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                background: #080808;
                color: white;
                font-family: Arial, sans-serif;
                text-align: center;
                padding: 20px;
            }
            img {
                width: 95%;
                max-width: 900px;
                border: 2px solid #e8102e;
                border-radius: 10px;
                background: #111;
            }
            p { color: #aaa; }
        </style>
    </head>
    <body>
        <h1>USB Camera 1</h1>
        <p>Live camera stream</p>
        <img src="/video" alt="USB Camera 1">
        <p>Stream: /video</p>
        <p>Status: <a href="/status" style="color:#e8102e">Check camera status</a></p>
    </body>
    </html>
    """


@app.route("/video")
def video():
    if camera is None or not camera.isOpened():
        return "USB Camera 1 is not available.", 503

    return Response(
        generate_video(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "X-Content-Type-Options": "nosniff"
        }
    )


@app.route("/camera/1")
def camera_one():
    frame = get_frame_jpeg()

    if frame is None:
        return "USB Camera 1 is not available.", 503

    return Response(
        frame,
        mimetype="image/jpeg",
        headers={"Cache-Control": "no-store"}
    )


@app.route("/status")
def status():
    available = camera is not None and camera.isOpened()

    return jsonify({
        "camera": camera_label or "USB Camera 1",
        "index": camera_index,
        "status": "online" if available else "offline",
        "available": available,
        "stream_url": "/video"
    }), 200 if available else 503


if __name__ == "__main__":
    try:
        if open_camera():
            print()
            print("USB Camera 1 is running.")
            print("Mini PC dashboard: http://localhost:5000/")
            print("Video stream:      http://localhost:5000/video")
            print("JPEG frame:        http://localhost:5000/camera/1")
            print("Camera status:     http://localhost:5000/status")
            print()
            print("Use Ctrl+C to stop the server.")

            app.run(
                host="0.0.0.0",
                port=5000,
                debug=False,
                threaded=True
            )
        else:
            print("Server not started because the USB camera was not detected.")

    except KeyboardInterrupt:
        print("Stopping USB Camera 1 server.")

    finally:
        if camera is not None:
            camera.release()
            print("Camera released.")