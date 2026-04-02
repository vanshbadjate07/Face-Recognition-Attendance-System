import os
import secrets
import pickle
import datetime
import cv2
import numpy as np
import face_recognition
from flask import Flask, render_template, request, jsonify, Response, send_file
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
import csv
import io

# Initialize App
app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(16)

# Use Absolute Path for DB
basedir = os.path.abspath(os.path.dirname(__file__))
db_path = os.path.join(basedir, 'instance', 'attendance.db')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + db_path

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Ensure instance folder exists
os.makedirs(os.path.dirname(db_path), exist_ok=True)

db = SQLAlchemy(app)

# Global Variable to hold Face Encodings
KNOWN_FACES = {"encodings": [], "names": []}
ENCODINGS_PATH = "encodings.pickle"

# --- Models ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False) # Roll No for students
    password = db.Column(db.String(120), nullable=False) # For simplicity, plain text (In prod use hashing)
    name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False) # 'student' or 'professor'
    
    # Relationships
    sessions = db.relationship('Session', backref='professor', lazy=True)
    attendances = db.relationship('Attendance', backref='student', lazy=True)

class Session(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False)
    professor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    start_time = db.Column(db.DateTime, default=datetime.datetime.now)
    end_time = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    
    # Define slots for display (can be dynamic, but hardcoded for now as per request)
    slot_name = db.Column(db.String(50)) # e.g. "10:00 AM - 10:50 AM"

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('session.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.datetime.now)
    status = db.Column(db.String(20), default='Present')

# --- Helper Functions ---
def load_encodings():
    global KNOWN_FACES
    if os.path.exists(ENCODINGS_PATH):
        print("[INFO] Loading encodings...")
        try:
            KNOWN_FACES = pickle.loads(open(ENCODINGS_PATH, "rb").read())
            print(f"[INFO] Loaded {len(KNOWN_FACES['encodings'])} encodings.")
        except Exception as e:
            print(f"[ERROR] Could not load encodings: {e}")
    else:
        print("[INFO] No encodings found. Please run train.py.")

def check_liveness(face_landmarks):
    # Simple heuristic: Check Eye Aspect Ratio (EAR)
    # This requires dlib landmarks (68 points). face_recognition uses dlib.
    # We will need a sequence of frames for blinking, but for a single frame check:
    # We can't robustly detect 'liveness' from one static frame easily without depth or IR.
    # However, to "prevent proxy", we can check if the face is 2D (phone screen) vs 3D using more advanced techniques
    # OR simpler: enforce the user is present by checking multiple frames over time.
    # For this MVP, we will rely on Face Recognition confidence and assume the client sends a live feed.
    # "Liveness" here will just be a placeholder for future 'Blink' check logic.
    return True

# --- Routes ---

@app.route('/')
def index():
    return render_template('index.html')

# API: Login (Dual Logic)
@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    role = data.get('role') # 'student' or 'staff'
    username = data.get('username')
    
    if role == 'student':
        # Student login: Enforce Password Check (Password should be PRN by default)
        password = data.get('password')
        user = User.query.filter_by(username=username, role='student').first()
        
        if user:
            # Check password
            if user.password == password:
                return jsonify({
                    "success": True,
                    "user": { "id": user.id, "name": user.name, "role": "student", "username": user.username }
                })
            else:
                 return jsonify({"success": False, "message": "Invalid Credentials (Password should be PRN)"})
        else:
            # Auto-create flow (Edge Case for first time from dataset)
            # If user exists in KNOWN_FACES, we allow creation IF password matches username (PRN)
            if username in KNOWN_FACES["names"] and password == username:
                # Auto-create
                new_student = User(username=username, password=username, name=f"Student {username}", role="student")
                db.session.add(new_student)
                db.session.commit()
                return jsonify({
                    "success": True,
                    "user": { "id": new_student.id, "name": new_student.name, "role": "student", "username": new_student.username }
                })
            return jsonify({"success": False, "message": "PRN not found. Ensure correct Password/PRN."})

    elif role == 'staff':
        password = data.get('password')
        user = User.query.filter_by(username=username, role='professor').first()
        if user and user.password == password:
            return jsonify({
                "success": True,
                "user": { "id": user.id, "name": user.name, "role": "professor", "username": user.username }
            })
        return jsonify({"success": False, "message": "Invalid Staff Credentials"})
    
    return jsonify({"success": False, "message": "Invalid Role"})

# API: Staff Registration
@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    name = data.get('name')
    username = data.get('username')
    password = data.get('password')
    
    if User.query.filter_by(username=username).first():
        return jsonify({"success": False, "message": "Username already exists"})
    
    new_staff = User(username=username, password=password, name=name, role="professor")
    db.session.add(new_staff)
    db.session.commit()
    
    return jsonify({"success": True, "message": "Staff account created! Please login."})

# API: Professor - Get Slots / History
@app.route('/api/prof/dashboard/<int:prof_id>')
def prof_dashboard(prof_id):
    sessions = Session.query.filter_by(professor_id=prof_id).order_by(Session.start_time.desc()).all()
    session_list = []
    for s in sessions:
        count = Attendance.query.filter_by(session_id=s.id).count()
        session_list.append({
            "id": s.id,
            "code": s.code,
            "slot": s.slot_name,
            "active": s.is_active,
            "date": s.start_time.strftime("%d-%m-%Y"),
            "count": count
        })
    return jsonify({"sessions": session_list})

# API: Start Session
@app.route('/api/session/start', methods=['POST'])
def start_session():
    data = request.json
    prof_id = data.get('prof_id')
    slot_name = data.get('slot_name')
    date_str = data.get('date') # YYYY-MM-DD
    
    # Generate simple 6 digit code with space for readability
    raw_code = secrets.randbelow(900000) + 100000
    code = f"{str(raw_code)[:3]} {str(raw_code)[3:]}" # "123 456"
    
    # Handle Date
    start_dt = datetime.datetime.now()
    if date_str:
        try:
            # Combine selected date with current time
            d = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
            t = datetime.datetime.now().time()
            start_dt = datetime.datetime.combine(d, t)
        except:
            pass # Fallback to now
            
    new_session = Session(code=str(raw_code), slot_name=slot_name, professor_id=prof_id, start_time=start_dt)
    db.session.add(new_session)
    db.session.commit()
    
    return jsonify({"success": True, "code": code, "session_id": new_session.id})

# API: Stop Session
@app.route('/api/session/stop', methods=['POST'])
def stop_session():
    data = request.json
    session_id = data.get('session_id')
    session = Session.query.get(session_id)
    if session:
        session.is_active = False
        db.session.commit()
        return jsonify({"success": True})
    return jsonify({"success": False})

# API: Get Session Live Data
@app.route('/api/session/live/<int:session_id>')
def session_live(session_id):
    count = Attendance.query.filter_by(session_id=session_id).count()
    return jsonify({"count": count})

# API: Student - Join Session
@app.route('/api/session/join', methods=['POST'])
def join_session():
    data = request.json
    code = data.get('code').replace(' ', '') # Remove spaces if any
    student_id = data.get('student_id')
    
    session = Session.query.filter_by(code=code, is_active=True).first()
    if not session:
        return jsonify({"success": False, "message": "Invalid or Inactive Code"})
    
    existing = Attendance.query.filter_by(session_id=session.id, student_id=student_id).first()
    if existing:
        return jsonify({"success": False, "message": "Attendance Already Marked!"})
        
    return jsonify({"success": True, "session_id": session.id})

# API: Mark Attendance (Robust Face Rec)
@app.route('/api/attendance/mark', methods=['POST'])
def mark_attendance():
    if 'image' not in request.files:
        return jsonify({"success": False, "message": "No image sent"})
    
    file = request.files['image']
    student_id = request.form.get('student_id')
    session_id = request.form.get('session_id')
    
    # Load Student
    student = User.query.get(student_id)
    if not student:
        return jsonify({"success": False, "message": "Student not found"})
    target_prn = student.username
    
    # Process Image
    in_memory = io.BytesIO(file.read())
    file_bytes = np.asarray(bytearray(in_memory.read()), dtype=np.uint8)
    image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    
    # Detect Faces
    boxes = face_recognition.face_locations(rgb, model="hog")
    if not boxes:
        return jsonify({"success": False, "message": "No face detected. Please position nicely."})
    
    encodings = face_recognition.face_encodings(rgb, boxes)
    
    # Check Logic:
    # We iterate through ALL faces in the frame.
    # For each face, we check if it matches the LOGGED IN STUDENT'S PRN.
    # We do NOT just checking "Who is this?". We ask "Is this specific student present in the frame?"
    
    match_confirmed = False
    
    # Filter known encodings to ONLY the target student's encodings for efficiency & strictness
    # (Assuming we loaded all into KNOWN_FACES, we filter by name)
    target_encodings = [e for i, e in enumerate(KNOWN_FACES["encodings"]) if KNOWN_FACES["names"][i] == target_prn]
    
    if not target_encodings:
         # Fallback: If no training data for this specific PRN, we can't verify.
         return jsonify({"success": False, "message": f"No training data found for PRN: {target_prn}. Please contact admin."})

    for unknown_face in encodings:
        # Compare unknown face against ALL of target student's known faces
        matches = face_recognition.compare_faces(target_encodings, unknown_face, tolerance=0.5)
        if True in matches:
            match_confirmed = True
            break
            
    if match_confirmed:
        new_attendance = Attendance(session_id=session_id, student_id=student_id)
        db.session.add(new_attendance)
        db.session.commit()
        return jsonify({"success": True, "message": "Verified! Attendance Marked."})
    
    # If we are here, we saw a face but it wasn't the target student.
    return jsonify({"success": False, "message": f"Face detected, but does not match student {target_prn}."})

# API: Delete Session
@app.route('/api/session/delete', methods=['POST'])
def delete_session():
    data = request.json
    session_id = data.get('session_id')
    # Optional: Check if user owns this session, but for now we trust the client logic (Staff Only)
    
    session = Session.query.get(session_id)
    if session:
        # Delete related attendance records first
        Attendance.query.filter_by(session_id=session.id).delete()
        db.session.delete(session)
        db.session.commit()
        return jsonify({"success": True, "message": "Session deleted."})
    return jsonify({"success": False, "message": "Session not found."})

# API: Export
@app.route('/api/session/export/<int:session_id>')
def export_attendance(session_id):
    session = Session.query.get(session_id)
    records = Attendance.query.filter_by(session_id=session_id).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['PRN', 'Time', 'Status']) # Removed Name
    
    for r in records:
        writer.writerow([r.student.username, r.timestamp.strftime("%H:%M:%S"), r.status])
        
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-disposition": f"attachment; filename=attendance_{session.code}.csv"}
    )

# --- Init DB & Load Encodings ---
with app.app_context():
    db.create_all()
    
    # Load Encodings First
    load_encodings()
    
    # Sync DB with Encodings (Auto-register students)
    if KNOWN_FACES["names"]:
        print(f"[INFO] Syncing {len(KNOWN_FACES['names'])} users from face data...")
        for name in set(KNOWN_FACES["names"]):
            if not User.query.filter_by(username=name).first():
                # Create Student User (Password = Roll No for simplicity)
                new_student = User(username=name, password=name, name=f"Student {name}", role="student")
                db.session.add(new_student)
                print(f"[INFO] Auto-created user: {name}")
        db.session.commit()

    # Create Default Professor if missing
    if not User.query.filter_by(role="professor").first():
        print("[INFO] Creating dummy professor...")
        prof = User(username="prof", password="password", name="Dr. Smith", role="professor")
        db.session.add(prof)
        db.session.commit()
    
    # Create Default Student 101 if missing (and not in encodings)
    if not User.query.filter_by(username="101").first():
         student = User(username="101", password="password", name="John Doe", role="student")
         db.session.add(student)
         db.session.commit()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
