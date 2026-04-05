"""
universal_monitoring_system.py
- Sends universal monitoring alerts directly to Telegram.
- Exposes a minimal web dashboard using Flask.
"""

import cv2, time, os, requests, threading
import numpy as np
import mediapipe as mp
from flask import Flask, render_template, Response, jsonify

app = Flask(__name__)

# ================== TELEGRAM CONFIG ==================
BOT_TOKEN = "8459061712:AAGSS2cebHm310o15SRcDlO3ROYdXaXRlBA"
CHAT_ID = 1847643019   # your Telegram chat ID

def send_telegram(msg: str):
    """Send message to Telegram chat."""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    try:
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg})
        print("[TELEGRAM] Sent:", msg)
    except Exception as e:
        print("❌ Telegram error:", e)

# ================== MEDIAPIPE SETUP ==================
mp_hands = mp.solutions.hands
mp_face = mp.solutions.face_mesh
mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils

hands = mp_hands.Hands(min_detection_confidence=0.5, min_tracking_confidence=0.5)
face_mesh = mp_face.FaceMesh(refine_landmarks=True,
                            min_detection_confidence=0.5, min_tracking_confidence=0.5)
pose = mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5)

# ================== MOVEMENT MONITORING ==================
MOVEMENT_THRESHOLD = 5000
IMOBILITY_SECONDS = 12
movement_history = []

def frame_movement(prev_gray, cur_gray):
    diff = cv2.absdiff(prev_gray, cur_gray)
    blur = cv2.GaussianBlur(diff, (5,5), 0)
    _, th = cv2.threshold(blur, 20, 255, cv2.THRESH_BINARY)
    return int(np.sum(th) / 255)

# ================== EYE-BLINK HELPER ==================
def eye_aspect_ratio(landmarks, eye_idx, w, h):
    pts = [(int(landmarks[i].x * w), int(landmarks[i].y * h)) for i in eye_idx]
    def dist(a, b): return np.linalg.norm(np.array(a)-np.array(b))
    return (dist(pts[1], pts[5]) + dist(pts[2], pts[4])) / (2.0 * dist(pts[0], pts[3]))

# ================== EMOTION HEURISTIC ==================
def detect_emotion(landmarks, w, h):
    left_brow = landmarks[70]; right_brow = landmarks[300]
    mouth_left = landmarks[61]; mouth_right = landmarks[291]
    mouth_top = landmarks[13]; mouth_bottom = landmarks[14]
    left_eye_top, left_eye_bottom = landmarks[159], landmarks[145]

    def to_xy(lm): return int(lm.x*w), int(lm.y*h)
    l_brow, r_brow = to_xy(left_brow), to_xy(right_brow)
    m_left, m_right, m_top, m_bottom = to_xy(mouth_left), to_xy(mouth_right), to_xy(mouth_top), to_xy(mouth_bottom)
    l_eye_t, l_eye_b = to_xy(left_eye_top), to_xy(left_eye_bottom)

    mouth_width = np.linalg.norm(np.array(m_left) - np.array(m_right))
    mouth_height = np.linalg.norm(np.array(m_top) - np.array(m_bottom))
    brow_dist = abs(l_brow[1]-r_brow[1])
    eye_openness = abs(l_eye_t[1]-l_eye_b[1])

    if eye_openness < 3 and mouth_height > 0.25*mouth_width:
        return "Pain"
    elif brow_dist > 25 and mouth_height < 0.15*mouth_width:
        return "Sad"
    else:
        return "Neutral"

# ================== STATE TRACKING ==================
global_state = {
    "status": "Normal",
    "alert_message": "System active and monitoring...",
    "recent_alerts": [],
    "timestamp": time.time(),
    "camera_available": True
}
global_frame = None

def update_state(status, alert_msg):
    global_state["status"] = status
    global_state["alert_message"] = alert_msg
    global_state["timestamp"] = time.time()
    
def notify_alert(status, full_msg):
    send_telegram(full_msg)
    update_state(status, full_msg)
    
    # Store in history
    timestamp_str = time.strftime("%H:%M:%S")
    global_state["recent_alerts"].insert(0, f"[{timestamp_str}] {full_msg}")
    global_state["recent_alerts"] = global_state["recent_alerts"][:5]

# ================== CAMERA THREAD ==================
def camera_loop(cam_source=0):
    global global_frame, movement_history
    
    cap = cv2.VideoCapture(cam_source)
    if not cap.isOpened():
        print("❌ Camera not available")
        global_state["camera_available"] = False
        update_state("System Error", "Camera not available")
        return

    prev_gray = None
    last_state_change = 0
    last_activity_time = time.time()
    
    # Thresholds for severity levels
    TH_WARNING = 5
    TH_EMERGENCY = 10
    TH_CRITICAL = 15

    EAR_THRESH = 0.22
    BLINK_CONSEC_FRAMES = 2
    blink_counter = 0

    while True:
        ret, frame = cap.read()
        if not ret: 
            global_state["camera_available"] = False
            break

        small = cv2.resize(frame, (640, 480))
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        h, w = small.shape[:2]

        current_time = time.time()
        activity_detected = False
        distress_detected = False

        # 1. Physical Movement Detection
        if prev_gray is not None:
            mv = frame_movement(prev_gray, gray)
            if mv > MOVEMENT_THRESHOLD:
                activity_detected = True
        prev_gray = gray.copy()

        # 2. Face & Emotion Analysis
        face_results = face_mesh.process(rgb)
        if face_results.multi_face_landmarks:
            fm = face_results.multi_face_landmarks[0]
            mp_drawing.draw_landmarks(small, fm, mp_face.FACEMESH_CONTOURS)

            # Emotion / Distress Check
            emotion = detect_emotion(fm.landmark, w, h)
            if emotion in ["Sad", "Pain"]:
                distress_detected = True
            
            # Eye Blink Check
            LEFT_EYE = [33,160,158,133,153,144]
            RIGHT_EYE = [362,385,387,263,373,380]
            ear = (eye_aspect_ratio(fm.landmark, LEFT_EYE, w, h) +
                   eye_aspect_ratio(fm.landmark, RIGHT_EYE, w, h))/2.0
            
            if ear < EAR_THRESH:
                blink_counter += 1
            else:
                if blink_counter >= BLINK_CONSEC_FRAMES:
                    activity_detected = True
                blink_counter = 0

        # Update activity timestamp
        if activity_detected:
            last_activity_time = current_time

        # --- INTELLIGENT STATE EVALUATION ---
        no_activity_duration = current_time - last_activity_time
        new_status = "Normal"
        new_msg = "System active and monitoring..."

        if no_activity_duration > TH_CRITICAL:
            new_status = "Critical"
            new_msg = "Critical condition detected: High-risk inactivity"
        elif distress_detected and no_activity_duration > TH_WARNING:
            new_status = "Critical"
            new_msg = "Critical condition detected: Distress with no activity"
        elif no_activity_duration > TH_EMERGENCY:
            new_status = "Unresponsive"
            new_msg = "Emergency: No response detected"
        elif no_activity_duration > TH_WARNING:
            new_status = "Distress"
            new_msg = "Person may need attention: Inactivity detected"
        elif distress_detected:
            new_status = "Distress"
            new_msg = "Person may need attention: Distress signals detected"
        else:
            new_status = "Normal"
            new_msg = "Stable: Individual monitoring active"

        # Only notify if status changed or enough time passed in high-risk states
        if new_status != global_state["status"]:
            if new_status in ["Unresponsive", "Critical"]:
                notify_alert(new_status, f"🚨 {new_msg}")
            else:
                update_state(new_status, new_msg)
            last_state_change = current_time

        global_frame = small
        time.sleep(0.01)

    cap.release()

# ================== FLASK ENDPOINTS ==================
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/state")
def get_state():
    return jsonify({
        "status": global_state["status"],
        "alert": global_state["alert_message"],
        "recent_alerts": global_state.get("recent_alerts", []),
        "camera": global_state["camera_available"]
    })

def gen_frames():
    while True:
        if global_frame is None:
            time.sleep(0.1)
            continue
        ret, buffer = cv2.imencode('.jpg', global_frame)
        if not ret: continue
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

# ================== MAIN ==================
if __name__ == "__main__":
    t = threading.Thread(target=camera_loop, args=(0,), daemon=True)
    t.start()
    
    # Disable reloader to prevent camera binding issues
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)