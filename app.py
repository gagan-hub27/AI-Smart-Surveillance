from flask import Flask, render_template, Response, request, redirect, session, jsonify
import cv2, face_recognition, model, datetime, csv, os
import smtplib
from email.mime.text import MIMEText
import threading
import winsound

app = Flask(__name__)
app.secret_key = "secret123"

print("⏳ Loading AI...")
model.load_dataset()
print("✅ Ready")

camera = None
running = False
last_result = "Safe"

USERNAME = "admin"
PASSWORD = "1234"

frame_count = 0
cached_faces = []
last_alert_time = 0

tracked_people = {}
next_id = 1

# ✅ LOG FILE
if not os.path.exists("logs.csv"):
    with open("logs.csv", "w", newline="") as f:
        csv.writer(f).writerow(["Time", "Name"])

last_logged = {}

def log_detection(name):
    global last_logged
    now = datetime.datetime.now()

    if name in last_logged:
        if (now - last_logged[name]).seconds < 5:
            return

    last_logged[name] = now

    with open("logs.csv", "a", newline="") as f:
        csv.writer(f).writerow([now.strftime("%Y-%m-%d %H:%M:%S"), name])


def get_person_id(x, y):
    global tracked_people, next_id

    for pid, (px, py) in tracked_people.items():
        if abs(px - x) < 60 and abs(py - y) < 60:
            tracked_people[pid] = (x, y)
            return pid

    tracked_people[next_id] = (x, y)
    next_id += 1
    return next_id - 1


# 📡 EMAIL ALERT
def send_email_alert(name):
    try:
        sender = "your_email@gmail.com"
        receiver = "receiver@gmail.com"
        password = "your_app_password"

        msg = MIMEText(f"🚨 Criminal {name} detected!")
        msg['Subject'] = "Alert"

        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(sender, password)
        server.send_message(msg)
        server.quit()
    except:
        pass


# 🔊 ALARM
def play_alarm():
    try:
        winsound.Beep(1200, 800)
    except:
        pass


# 🔐 LOGIN
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        if request.form['username'] == USERNAME and request.form['password'] == PASSWORD:
            session['user'] = USERNAME
            return redirect('/')
        return render_template('login.html', error="Invalid")
    return render_template('login.html')


@app.route('/')
def index():
    if 'user' not in session:
        return redirect('/login')
    return render_template('index.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')


# 📊 DASHBOARD
@app.route('/dashboard')
def dashboard():
    imgs = os.listdir("static/captures") if os.path.exists("static/captures") else []
    return render_template("dashboard.html", images=imgs)


# 🗑 DELETE IMAGE
@app.route('/delete/<filename>')
def delete_file(filename):
    path = os.path.join("static/captures", filename)
    if os.path.exists(path):
        os.remove(path)
    return "ok"


# 📈 ANALYTICS
@app.route('/analytics')
def analytics():
    safe, criminal = get_counts()
    return render_template("analytics.html", counts={"Safe": safe, "Criminal": criminal})


# 🔄 ANALYTICS API
@app.route('/analytics-data')
def analytics_data():
    safe, criminal = get_counts()
    return jsonify({"safe": safe, "criminal": criminal})


def get_counts():
    safe = 0
    criminal = 0

    if os.path.exists("logs.csv"):
        with open("logs.csv") as f:
            for r in csv.reader(f):
                if len(r) < 2:
                    continue
                if "criminal" in r[1].lower():
                    criminal += 1
                else:
                    safe += 1

    return safe, criminal


# 📤 UPLOAD (STUDENT / CRIMINAL)
@app.route('/upload', methods=['GET','POST'])
def upload():
    if request.method == 'POST':
        f = request.files['image']
        name = request.form['name']
        category = request.form['type']

        os.makedirs(f"dataset/{category}", exist_ok=True)
        f.save(f"dataset/{category}/{name}.jpg")

        model.load_dataset()
        return redirect('/?success=1')

    return render_template("upload.html")


# 📸 CAPTURE
@app.route('/capture')
def capture():
    if camera:
        ret, frame = camera.read()
        if ret:
            os.makedirs("static/captures", exist_ok=True)
            name = datetime.datetime.now().strftime("%Y%m%d_%H%M%S.jpg")
            cv2.imwrite(f"static/captures/{name}", frame)
    return "ok"


# 🎥 CAMERA CONTROL
def start_camera():
    global camera, running
    if camera is None or not camera.isOpened():
        camera = cv2.VideoCapture(0)
    running = True


def stop_camera():
    global running, camera
    running = False
    if camera:
        camera.release()
        camera = None


# 🎥 STREAM
def generate_frames():
    global frame_count, cached_faces, last_result, last_alert_time

    while True:
        if not running:
            last_result = "Safe"
            break

        success, frame = camera.read()
        if not success:
            continue

        frame = cv2.flip(frame, 1)
        frame = cv2.resize(frame, (640, 480))

        frame_count += 1
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        if frame_count % 5 == 0:
            cached_faces = []
            small = cv2.resize(rgb, (0,0), fx=0.5, fy=0.5)

            faces = face_recognition.face_locations(small)

            for (top, right, bottom, left) in faces:

                top *= 2
                right *= 2
                bottom *= 2
                left *= 2

                face_img = frame[int(top):int(bottom), int(left):int(right)]

                if face_img.size == 0:
                    continue

                name, conf, ptype = model.recognize(face_img)

                cached_faces.append((left, top, right, bottom, name, conf, ptype))

        for (l,t,r,b,name,conf,ptype) in cached_faces:

            cx = int((l+r)/2)
            cy = int((t+b)/2)

            pid = get_person_id(cx, cy)

            label = f"ID {pid} | {name} - {conf}%"

            if ptype == "criminals":
                color = (0,0,255)
                last_result = f"🚨 Criminal Detected: {name}"

                now = datetime.datetime.now().timestamp()
                if now - last_alert_time > 10:
                    last_alert_time = now
                    threading.Thread(target=play_alarm).start()
                    threading.Thread(target=send_email_alert, args=(name,)).start()

            elif name == "Unknown":
                color = (0,255,255)
                last_result = "Safe"
            else:
                color = (0,255,0)
                last_result = "Safe"

            cv2.rectangle(frame,(int(l),int(t)),(int(r),int(b)),color,2)
            cv2.putText(frame,label,(int(l),int(t-10)),
                        cv2.FONT_HERSHEY_SIMPLEX,0.6,color,2)

            if name != "Unknown":
                log_detection(f"{name} (ID {pid})")

        cv2.putText(frame,f"People: {len(cached_faces)}",(10,30),
                    cv2.FONT_HERSHEY_SIMPLEX,1,(255,255,255),2)

        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue

        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')


@app.route('/start')
def start():
    start_camera()
    return "ok"


@app.route('/stop')
def stop():
    global last_result
    stop_camera()
    last_result = "Safe"
    return "ok"


@app.route('/video')
def video():
    return Response(generate_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/status')
def status():
    return jsonify({"result": last_result})


if __name__ == "__main__":
    app.run(debug=True)