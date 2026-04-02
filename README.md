# Face Recognition Attendance System

A web-based student attendance system using real-time face recognition. Professors create time-bounded sessions with a 6-digit code; students verify their identity via webcam before attendance is recorded.

---

## Features

- Face recognition using HOG + dlib ResNet (128-D embeddings)
- Session-based attendance with cryptographically generated codes
- Duplicate attendance prevention
- Live attendance count (updates every 2s)
- CSV export per session
- Browser-based — no client installation required

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python, Flask 3.1.3 |
| Database | SQLite via Flask-SQLAlchemy |
| Face Recognition | face-recognition 1.3.0 (dlib 20.0.1) |
| Image Processing | OpenCV 4.13 |
| Frontend | HTML, CSS, Vanilla JS |

---

## Project Structure

```
├── app.py              # Flask app — routes, models, face matching logic
├── train.py            # Offline training script — generates encodings.pickle
├── encodings.pickle    # Serialized face embeddings (auto-generated)
├── instance/
│   └── attendance.db   # SQLite database (auto-created)
├── dataset/
│   └── <PRN>/          # Student face images (one folder per student)
├── templates/
│   └── index.html      # Single-page web UI
└── static/
    ├── js/main.js
    └── css/style.css
```

---

## Setup

**Requirements:** Python 3.8+, pip

```bash
# 1. Clone the repo
https://github.com/vanshbadjate07/Face-Recognition-Attendance-System.git
cd Face-Recognition-Attendance-System

# 2. Install dependencies
pip install -r requirements.txt

# 3. Add student face images
#    Create a folder named by PRN inside dataset/
#    e.g., dataset/<PRN>/photo.jpg
# 4. Train the face encodings
python train.py

# 5. Run the app
python app.py
```

Open `http://localhost:5000` in your browser.

---

## Usage

**Professor**
1. Log in with staff credentials
2. Select a time slot and start a session — a 6-digit code is generated
3. Share the code with students
4. Monitor live attendance count
5. Stop session when done; export CSV if needed

**Student**
1. Log in with PRN (username = password = PRN by default)
2. Enter the session code provided by the professor
3. Click Capture — the webcam verifies your face
4. Attendance is marked if face matches

---

## Notes

- Default professor credentials: `prof` / `password` — **change before any real use**
- This is a prototype. Not recommended for production without:
  - Password hashing
  - Liveness detection
  - HTTPS

---

## License

MIT