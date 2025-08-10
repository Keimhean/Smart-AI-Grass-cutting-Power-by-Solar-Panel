import threading
import time
import cv2
import numpy as np
import serial
import requests
from flask import Flask, render_template, Response, jsonify, request
from picamera2 import Picamera2  # PiCamera2 library

# ====== Config ======
BOT_TOKEN = "7789955848:AAG2h82w5tCamO9DjIKRoKhtWSyDoPXCMQc"
CHAT_ID = "852650144"
TELEGRAM_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

SERIAL_PORT = "/dev/ttyACM0"  # Change to your Arduino's port
BAUD_RATE = 9600

GREEN_THRESHOLD = 0.15  # 15% green threshold to start motor

# ====== Globals ======
motor_running = False
green_ratio = 0.0
latest_frame = None
lock = threading.Lock()

# ====== Serial Setup ======
try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    time.sleep(2)
    ser.reset_input_buffer()
except Exception as e:
    print(f"Serial error: {e}")
    ser = None

app = Flask(__name__)

# ====== Helper Functions ======
def send_serial(cmd):
    global ser
    if ser:
        ser.write((cmd + "\n").encode())
        print(f"[Serial] Sent: {cmd}")

def send_telegram(message):
    try:
        requests.post(f"{TELEGRAM_URL}/sendMessage",
                      data={"chat_id": CHAT_ID, "text": message})
        print(f"[Telegram] Sent: {message}")
    except Exception as e:
        print(f"Telegram error: {e}")

def read_telegram_commands():
    """Poll Telegram updates, handle /on and /off commands"""
    global motor_running
    try:
        res = requests.get(f"{TELEGRAM_URL}/getUpdates?timeout=10").json()
        if "result" in res:
            for update in res["result"]:
                if "message" in update and "text" in update["message"]:
                    text = update["message"]["text"].lower()
                    chat_id = update["message"]["chat"]["id"]
                    if chat_id != int(CHAT_ID):
                        continue

                    if text == "/on" and not motor_running:
                        send_serial("IBT_ON")
                        motor_running = True
                        send_telegram("ម៉ូទ័របើកដោយ Telegram")
                    elif text == "/off" and motor_running:
                        send_serial("IBT_OFF")
                        motor_running = False
                        send_telegram("ម៉ូទ័របិទដោយ Telegram")

    except Exception as e:
        print(f"Telegram poll error: {e}")

# ====== Camera Thread ======
def camera_thread():
    global latest_frame, green_ratio, motor_running

    picam2 = Picamera2()
    picam2.configure(picam2.create_preview_configuration(
        main={"format": "BGR888", "size": (640, 480)}
    ))
    picam2.start()

    while True:
        frame = picam2.capture_array()

        # HSV color detection for green
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        lower_green = np.array([35, 50, 50])
        upper_green = np.array([85, 255, 255])
        mask = cv2.inRange(hsv, lower_green, upper_green)

        green_ratio = np.count_nonzero(mask) / mask.size

        # Motor control
        if green_ratio > GREEN_THRESHOLD and not motor_running:
            send_serial("IBT_ON")
            motor_running = True
            send_telegram(f"🟢 Cutting started. Green coverage: {green_ratio*100:.1f}%")
        elif green_ratio <= GREEN_THRESHOLD and motor_running:
            send_serial("IBT_OFF")
            motor_running = False
            send_telegram("🔴 Cutting stopped - not enough green.")

        # Overlay info
        cv2.putText(frame, f"Green: {green_ratio*100:.1f}%", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0,255,0), 2)
        cv2.putText(frame, f"Motor: {'ON' if motor_running else 'OFF'}", (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 1,
                    (0,0,255) if not motor_running else (0,255,0), 2)

        with lock:
            latest_frame = cv2.imencode('.jpg', frame)[1].tobytes()

        time.sleep(0.1)

# ====== Video Stream ======
def generate_video():
    while True:
        with lock:
            if latest_frame is None:
                continue
            frame = latest_frame
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

# ====== Flask Routes ======
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    return Response(generate_video(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/status')
def status():
    return jsonify({
        "motor": "ON" if motor_running else "OFF",
        "green_ratio": round(green_ratio*100, 2)
    })

@app.route('/control', methods=['POST'])
def control():
    global motor_running
    cmd = request.form.get('cmd')
    if cmd == "on" and not motor_running:
        send_serial("IBT_ON")
        motor_running = True
        send_telegram("ម៉ូទ័របើកពី Web UI")
        return jsonify({"status": "ok", "motor": "ON"})
    elif cmd == "off" and motor_running:
        send_serial("IBT_OFF")
        motor_running = False
        send_telegram("ម៉ូទ័របិទពី Web UI")
        return jsonify({"status": "ok", "motor": "OFF"})
    return jsonify({"status": "error", "message": "Invalid command or state"})

# ====== Main ======
if __name__ == "__main__":
    # Start camera capture thread
    t = threading.Thread(target=camera_thread, daemon=True)
    t.start()

    # Poll telegram commands every 10 seconds in background
    def telegram_poll_loop():
        while True:
            read_telegram_commands()
            time.sleep(10)
    t2 = threading.Thread(target=telegram_poll_loop, daemon=True)
    t2.start()

    app.run(host='0.0.0.0', port=5003)
