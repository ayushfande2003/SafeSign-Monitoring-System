const stateEl = document.getElementById('ai-state');
const alertEl = document.getElementById('latest-alert');
const alertListEl = document.getElementById('alert-list');
const camStatusEl = document.getElementById('camera-status');
const stateCardEl = document.getElementById('state-card');

async function fetchState() {
    try {
        const res = await fetch('/api/state');
        if (!res.ok) return;
        const data = await res.json();

        // Update Camera Status
        if (data.camera) {
            camStatusEl.textContent = 'System Active';
            camStatusEl.className = 'status-badge camera-ok';
        } else {
            camStatusEl.textContent = 'Camera Failed';
            camStatusEl.className = 'status-badge camera-fail';
        }

        // Update State
        stateEl.textContent = data.status;
        stateEl.className = `state ${data.status.replace(/ /g, '')}`;

        // Update State Card Border highlighting
        if (data.status === 'Normal') {
            stateCardEl.style.borderColor = 'transparent';
        } else if (data.status === 'Distress') {
            stateCardEl.style.borderColor = 'var(--color-distress)';
        } else if (data.status === 'Unresponsive') {
            stateCardEl.style.borderColor = 'var(--color-unresponsive)';
        } else if (data.status === 'Critical') {
            stateCardEl.style.borderColor = 'var(--color-critical)';
        }

        // Update Alert String
        alertEl.textContent = data.alert;

        // Update Alert History
        if (data.recent_alerts && alertListEl) {
            alertListEl.innerHTML = '';
            data.recent_alerts.forEach(alertText => {
                const li = document.createElement('li');
                li.textContent = alertText;
                alertListEl.appendChild(li);
            });
        }

    } catch (e) {
        console.error('Error fetching state:', e);
        // If server connection is lost
        stateEl.textContent = 'Disconnected';
        stateEl.className = 'state';
        stateCardEl.style.borderColor = 'transparent';
        alertEl.textContent = 'Lost connection to monitoring system.';
    }
}

// Poll state every 500ms
setInterval(fetchState, 500);
fetchState();
