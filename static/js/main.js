// State
let currentUser = null;
let currentSessionId = null;
let liveInterval = null;
let videoStream = null;

// DOM Helpers
const getVal = (id) => document.getElementById(id).value;
const setTxt = (id, txt) => document.getElementById(id).innerText = txt;
const hide = (id) => document.getElementById(id).classList.add('hidden');
const show = (id) => document.getElementById(id).classList.remove('hidden');

// --- Tab Switching ---
function switchTab(role) {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    event.target.classList.add('active');

    if (role === 'student') {
        show('student-login-form');
        hide('staff-login-form');
        hide('staff-register-form');
    } else {
        hide('student-login-form');
        show('staff-login-form');
    }
    setTxt('login-feedback', '');
}
window.switchTab = switchTab; // Expose to HTML

// --- Toggle Register/Login ---
document.getElementById('show-register').addEventListener('click', () => {
    hide('staff-login-form');
    show('staff-register-form');
});
document.getElementById('show-login').addEventListener('click', () => {
    hide('staff-register-form');
    show('staff-login-form');
});

// --- Login Logic ---
async function handleLogin(role, payload) {
    setTxt('login-feedback', 'Authenticating...');
    try {
        const res = await fetch('/api/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ role, ...payload })
        });
        const data = await res.json();

        if (data.success) {
            currentUser = data.user;
            document.getElementById('login-section').classList.add('hidden');
            if (role === 'student') initStudent();
            else initStaff();
        } else {
            setTxt('login-feedback', data.message);
        }
    } catch (e) {
        setTxt('login-feedback', 'Server Error');
    }
}

// Student Login Submit
document.getElementById('form-student-login').addEventListener('submit', (e) => {
    e.preventDefault();
    handleLogin('student', {
        username: getVal('student-prn'),
        password: getVal('student-pass')
    });
});

// Staff Login Submit
document.getElementById('form-staff-login').addEventListener('submit', (e) => {
    e.preventDefault();
    handleLogin('staff', { username: getVal('staff-username'), password: getVal('staff-password') });
});

// Staff Register Submit
document.getElementById('form-staff-register').addEventListener('submit', async (e) => {
    e.preventDefault();
    setTxt('login-feedback', 'Creating Account...');

    const payload = {
        name: getVal('reg-name'),
        username: getVal('reg-username'),
        password: getVal('reg-password')
    };

    const res = await fetch('/api/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    setTxt('login-feedback', data.message);
    if (data.success) {
        document.getElementById('form-staff-register').reset();
        setTimeout(() => document.getElementById('show-login').click(), 1000);
    }
});

// Logout
const logout = () => location.reload();
document.getElementById('prof-logout').addEventListener('click', logout);
document.getElementById('student-logout').addEventListener('click', logout);


// --- PROFESSOR LOGIC ---
function initStaff() {
    show('prof-section');
    setTxt('prof-name-display', currentUser.name);

    // Set Date Picker to Today
    const today = new Date().toISOString().split('T')[0];
    document.getElementById('session-date').value = today;

    loadHistory();
}

async function loadHistory() {
    const res = await fetch(`/api/prof/dashboard/${currentUser.id}`);
    const data = await res.json();
    const list = document.getElementById('session-history-list');

    if (data.sessions.length === 0) {
        list.innerHTML = '<div class="empty-state">No sessions yet.</div>';
        return;
    }

    list.innerHTML = data.sessions.map(s => `
        <li>
            <div class="session-details">
                <strong>${s.code}</strong>
                <div class="slot-chips">
                    ${s.slot.split(', ').map(sl => `<span class="slot-tag">${sl}</span>`).join('')}
                </div>
                <small class="date-text">${s.date}</small>
            </div>
            
            <div class="session-actions">
                ${s.active
            ? '<span class="status-live">● LIVE</span>'
            : `<a href="/api/session/export/${s.id}" class="btn-icon btn-download" title="Download CSV"><i class="fa-solid fa-download"></i></a>`
        }
                <div class="badge">${s.count}</div>
                <button onclick="deleteSession(${s.id})" class="btn-icon btn-delete" title="Delete Session"><i class="fa-solid fa-trash"></i></button>
            </div>
        </li>
    `).join('');
}

window.deleteSession = async (id) => {
    if (!confirm("Are you sure you want to delete this session? This cannot be undone.")) return;

    const res = await fetch('/api/session/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: id })
    });
    const data = await res.json();
    if (data.success) {
        loadHistory();
    } else {
        alert(data.message);
    }
};

document.getElementById('start-session-btn').addEventListener('click', async () => {
    // Get all checked slots
    const checkboxes = document.querySelectorAll('.slot-checkbox:checked');
    if (checkboxes.length === 0) return alert("Please select at least one slot.");

    const slots = Array.from(checkboxes).map(cb => cb.value).join(', ');

    const dateVal = document.getElementById('session-date').value;

    document.getElementById('start-session-btn').disabled = true;

    const res = await fetch('/api/session/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prof_id: currentUser.id, slot_name: slots, date: dateVal })
    });
    const data = await res.json();

    if (data.success) {
        currentSessionId = data.session_id;
        hide('start-session-btn');
        // Hide config Area
        document.querySelector('.slot-selector-container').classList.add('hidden');
        document.querySelector('.card.control-card h3').innerText = "Session Active";

        show('active-session-ui');
        setTxt('session-code-display', data.code);

        liveInterval = setInterval(async () => {
            const r = await fetch(`/api/session/live/${currentSessionId}`);
            const d = await r.json();
            setTxt('live-count', d.count);
        }, 2000);
    }
});

document.getElementById('stop-session-btn').addEventListener('click', async () => {
    await fetch('/api/session/stop', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: currentSessionId })
    });
    clearInterval(liveInterval);
    hide('stop-session-btn'); // Hide stop button

    const link = document.getElementById('export-link');
    link.href = `/api/session/export/${currentSessionId}`;
    show('export-link');

    // Add "Start New" button dynamically if not existing
    let newBtn = document.getElementById('start-new-btn');
    if (!newBtn) {
        newBtn = document.createElement('button');
        newBtn.id = "start-new-btn";
        newBtn.className = "btn btn-primary mt-4";
        newBtn.innerHTML = '<i class="fa-solid fa-plus"></i> Start New Session';
        newBtn.onclick = resetSessionUI;
        document.getElementById('active-session-ui').appendChild(newBtn);
    }
    show('start-new-btn');

    // Refresh history
    loadHistory();
});

function resetSessionUI() {
    hide('active-session-ui');
    hide('export-link');
    hide('start-new-btn');

    document.querySelector('.slot-selector-container').classList.remove('hidden');
    document.querySelector('.card.control-card h3').innerText = "New Session Configuration";

    const startBtn = document.getElementById('start-session-btn');
    startBtn.disabled = false;
    show('start-session-btn');

    // Reset inputs? Optional.
    document.querySelectorAll('.slot-checkbox').forEach(c => c.checked = false);
    document.getElementById('stop-session-btn').classList.remove('hidden'); // Reset for next time
}


// --- STUDENT LOGIC ---
function initStudent() {
    show('student-section');
    setTxt('student-name-display', currentUser.name);
}

document.getElementById('join-btn').addEventListener('click', async () => {
    const code = getVal('session-code-input');
    const err = document.getElementById('join-error');
    err.innerText = "Verifying...";

    const res = await fetch('/api/session/join', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code, student_id: currentUser.id })
    });
    const data = await res.json();

    if (data.success) {
        currentSessionId = data.session_id;
        hide('join-panel');
        show('camera-panel');
        startCamera();
        err.innerText = "";
    } else {
        err.innerText = data.message;
    }
});

async function startCamera() {
    const video = document.getElementById('video');
    try {
        videoStream = await navigator.mediaDevices.getUserMedia({ video: true });
        video.srcObject = videoStream;
    } catch (e) {
        alert("Camera permission is required!");
    }
}

document.getElementById('mark-attendance-btn').addEventListener('click', async () => {
    const video = document.getElementById('video');
    const canvas = document.getElementById('canvas');
    const btn = document.getElementById('mark-attendance-btn');
    const status = document.getElementById('camera-status');

    btn.disabled = true;
    status.innerText = "Analyzing Face...";
    status.style.color = "yellow";

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d').drawImage(video, 0, 0);

    canvas.toBlob(async (blob) => {
        const fd = new FormData();
        fd.append('image', blob);
        fd.append('student_id', currentUser.id);
        fd.append('session_id', currentSessionId);

        try {
            const res = await fetch('/api/attendance/mark', { method: 'POST', body: fd });
            const data = await res.json();

            if (data.success) {
                videoStream.getTracks().forEach(t => t.stop());
                hide('camera-panel');
                show('success-panel');
            } else {
                status.innerText = data.message;
                status.style.color = "#ef4444";
                btn.disabled = false;
            }
        } catch (e) {
            btn.disabled = false;
        }
    }, 'image/jpeg');
});
