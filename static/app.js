const stateEl = document.getElementById('ai-state');
const alertEl = document.getElementById('latest-alert');
const alertListEl = document.getElementById('alert-list');
const camStatusEl = document.getElementById('camera-status');
const stateCardEl = document.getElementById('state-card');

// Alert Elements
const notificationBar = document.getElementById('notification-bar');
const emergencyOverlay = document.getElementById('emergency-overlay');
const overlayMsg = document.getElementById('overlay-msg');
const dismissBtn = document.getElementById('dismiss-alert');
const alertSound = document.getElementById('alert-sound');

let isAlertSnoozed = false;
let snoozeTimer = null;
let lastNotifStatus = "Normal";

// Request Notification Permission
if (Notification.permission === "granted") {
    notificationBar.classList.add('hidden');
} else if (Notification.permission !== "denied") {
    Notification.requestPermission().then(permission => {
        if (permission === "granted") {
            notificationBar.classList.add('hidden');
        }
    });
}

async function fetchState() {
    try {
        const res = await fetch('/api/state');
        if (!res.ok) return;
        const data = await res.json();

        // Update Camera Status and Main UI
        updateMainUI(data);

        // --- BROWSER ALERT LOGIC ---
        const status = data.status;
        const msg = data.alert;

        if (status === 'Normal') {
            resetAlerts();
            lastNotifStatus = "Normal";
        } else if (['Distress', 'Unresponsive', 'Critical'].includes(status)) {
            handleAlertTrigger(status, msg);
        }

    } catch (e) {
        console.error('Error fetching state:', e);
        stateEl.textContent = 'Disconnected';
        alertEl.textContent = 'Lost connection to monitoring system.';
    }
}

function updateMainUI(data) {
    if (data.camera) {
        camStatusEl.textContent = 'System Active';
        camStatusEl.className = 'status-badge camera-ok';
    } else {
        camStatusEl.textContent = 'Camera Failed';
        camStatusEl.className = 'status-badge camera-fail';
    }

    stateEl.textContent = data.status;
    stateEl.className = `state ${data.status.replace(/ /g, '')}`;

    if (data.status === 'Normal') {
        stateCardEl.style.borderColor = 'transparent';
    } else if (data.status === 'Distress') {
        stateCardEl.style.borderColor = 'var(--color-distress)';
    } else if (data.status === 'Unresponsive') {
        stateCardEl.style.borderColor = 'var(--color-unresponsive)';
    } else if (data.status === 'Critical') {
        stateCardEl.style.borderColor = 'var(--color-critical)';
    }

    alertEl.textContent = data.alert;

    if (data.recent_alerts && alertListEl) {
        alertListEl.innerHTML = '';
        data.recent_alerts.forEach(alertText => {
            const li = document.createElement('li');
            li.textContent = alertText;
            alertListEl.appendChild(li);
        });
    }
}

function handleAlertTrigger(status, msg) {
    // 1. Show UI Overlay
    if (!isAlertSnoozed) {
        emergencyOverlay.classList.remove('hidden');
        overlayMsg.textContent = `⚠️ ${status} Detected`;
        
        // 2. Play Sound
        if (alertSound.paused) {
            alertSound.play().catch(e => console.log("Sound play blocked by user interaction"));
        }
    }

    // 3. Desktop Notification (only once per state change)
    if (status !== lastNotifStatus && Notification.permission === "granted") {
        new Notification("Universal Monitoring Alert", {
            body: msg,
            icon: "/static/alert-icon.png" // Fallback to site icon if not exists
        });
        lastNotifStatus = status;
    }
}

function resetAlerts() {
    emergencyOverlay.classList.add('hidden');
    alertSound.pause();
    alertSound.currentTime = 0;
    isAlertSnoozed = false;
    clearTimeout(snoozeTimer);
}

// Dismiss Button Logic (Snooze for 10 seconds)
dismissBtn.addEventListener('click', () => {
    isAlertSnoozed = true;
    emergencyOverlay.classList.add('hidden');
    alertSound.pause();
    alertSound.currentTime = 0;

    // Clear existing timer and set new one
    clearTimeout(snoozeTimer);
    snoozeTimer = setTimeout(() => {
        isAlertSnoozed = false;
    }, 10000); // 10 second snooze
});

// Poll state every 500ms
setInterval(fetchState, 500);
fetchState();
