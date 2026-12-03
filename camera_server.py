from flask import Flask, Response
import cv2

app = Flask(__name__)

camera = cv2.VideoCapture(0)


def generate_frames():
    while True:
        success, frame = camera.read()

        if not success:
            break

        success, buffer = cv2.imencode(".jpg", frame)

        if not success:
            continue

        frame_bytes = buffer.tobytes()

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + frame_bytes
            + b"\r\n"
        )


@app.route("/")
def index():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Laptop Camera</title>
        <style>
            body {
                background: #080808;
                color: white;
                font-family: Arial, sans-serif;
                text-align: center;
                padding: 30px;
            }

            img {
                max-width: 90%;
                border: 2px solid #e8102e;
                border-radius: 10px;
            }
        </style>
    </head>
    <body>
        <h1>Laptop Camera Stream</h1>
        <img src="/video">
    </body>
    </html>
    """


@app.route("/video")
def video():
    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


if __name__ == "__main__":
    print("")
    print("========================================")
    print("     LAPTOP CAMERA STREAM SERVER")
    print("========================================")
    print("")
    print("Open this in Chrome:")
    print("http://localhost:5000")
    print("")
    print("Camera stream URL:")
    print("http://localhost:5000/video")
    print("")
    print("Press CTRL+C to stop.")
    print("")

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        threaded=True
    )