
let displayedNotifIds = new Set();

window.openFullNotification = function(notifData) {
    const modal = document.getElementById('notif-full-modal');
    if (!modal) return;

    // 1. Update Badge and Type
    const badge = document.getElementById('full-notif-badge');
    if (badge) badge.innerText = notifData.type || "Notification";
    
    // 2. Set Message Content
    const messageEl = document.getElementById('full-notif-message');
    if (messageEl) messageEl.innerHTML = notifData.message;
    
    // 3. Set formatted Timestamp (Philippines locale)
    const timeEl = document.getElementById('full-notif-time');
    if (timeEl && notifData.created_at) {
        const date = new Date(notifData.created_at);
        timeEl.innerText = date.toLocaleString('en-PH', { 
            month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' 
        });
    }

    // 4. Show Modal
    modal.style.display = 'flex';

    // 5. Remove bold class visually when opened
    const clickedElement = document.querySelector(`.individual-notifications[data-id="${notifData.id}"]`);
    if (clickedElement) {
        clickedElement.classList.remove('unread-bold');
    }

    fetch(`/api/notification/mark_read/${notifData.id}`, { method: 'POST' });
};

window.closeFullNotification = function() {
    const modal = document.getElementById('notif-full-modal');
    if (modal) modal.style.display = 'none';
};

/**
 * 3. NOTIFICATION POLLING LOGIC
 */
async function autoUpdateNotifications() {
    try {
        const response = await fetch('/api/get_latest_notifications');
        const notifications = await response.json();
        
        const container = document.getElementById('actual-notifications-container');
        if (!container) return;

        notifications.forEach(notif => {
            if (!displayedNotifIds.has(notif.id)) {
                
                // Remove placeholder message if it's the first notification
                const emptyMsg = container.querySelector('.no-notifs-msg');
                if (emptyMsg) emptyMsg.remove();

                // Check if is_read is false to apply bold styling
                const unreadClass = notif.is_read === false ? "unread-bold" : "";
                
                // Stringify the whole object for the modal function
                const safeNotifData = JSON.stringify(notif).replace(/'/g, "\\'");

                const html = `
                    <div class="individual-notifications animated-fade-in ${unreadClass}" 
                         data-id="${notif.id}" 
                         onclick='openFullNotification(${safeNotifData})'
                         style="cursor: pointer;">
                        <div class="notif-avatar">
                            <img src="/static/assets/notification-icon.png">
                        </div>
                        <div class="notif-content">
                            <span class="badge-hazard">${notif.type}</span>
                            <p class="notif-text">${notif.message}</p>
                        </div>
                    </div>
                `;

                container.insertAdjacentHTML('afterbegin', html);
                displayedNotifIds.add(notif.id);

                // Add red dot indicator to the bell icon
                const bellIcon = document.getElementById('notificationsNavBtn');
                if (bellIcon) bellIcon.style.borderTop = "";
            }
        });
    } catch (err) {
        console.error("Polling failed:", err);
    }
}

/**
 * 4. INITIALIZATION
 */
document.addEventListener('DOMContentLoaded', () => {
    // Collect notifications already rendered by the server (Jinja)
    const existing = document.querySelectorAll('.individual-notifications');
    existing.forEach(el => {
        const id = el.getAttribute('data-id');
        if (id) {
            displayedNotifIds.add(parseInt(id));
            el.style.cursor = "pointer";
            
            // To make Jinja-loaded notifications clickable, 
            // you'd typically pass the data via data-attributes or a global JS object.
        }
    });

    setInterval(autoUpdateNotifications, 100000); 
});

document.getElementById('profileModalClose').onclick = () => profileModal.classList.remove('show');

const notificationModal = document.getElementById('notification-container');

document.getElementById('notificationModalClose').onclick = () => notificationModal.classList.remove('show');


// Toggle between View and Edit sections
function toggleProfileEdit(isEditing) {
    const viewSection = document.getElementById('profile-view-section');
    const editSection = document.getElementById('profile-edit-section');

    if (isEditing) {
        viewSection.style.display = 'none';
        editSection.style.display = 'block';
    } else {
        viewSection.style.display = 'block';
        editSection.style.display = 'none';
    }
}

// Save logic
// Save logic
async function saveProfileNames() {
    const data = {
        first_name: document.getElementById('input-fname').value,
        middle_name: document.getElementById('input-mname').value,
        last_name: document.getElementById('input-lname').value,
        suffix: document.getElementById('input-suffix').value
    };

    const saveBtn = document.querySelector('.btn-save-names');
    saveBtn.innerText = "Saving...";
    saveBtn.disabled = true;

    try {
        const response = await fetch('/api/user/update_profile', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });

        if (response.ok) {
            // Hide the edit form
            document.getElementById('profile-edit-section').style.display = 'none';
            
            // Show success message and refresh button
            const successDiv = document.getElementById('profile-update-success');
            successDiv.style.display = 'block';
            
            document.getElementById('display-fname').innerText = data.first_name;
        } else {
            alert("Update failed. Please check your connection.");
            saveBtn.innerText = "Save Changes";
            saveBtn.disabled = false;
        }
    } catch (err) {
        console.error("Error:", err);
        saveBtn.innerText = "Save Changes";
        saveBtn.disabled = false;
    }
}

function refreshPage() {
    // This will redirect the user to your logout route
    window.location.href = '/logout';
}
// Function to show the overlay
async function showDashboard() {
    document.getElementById('statsDashboardOverlay').style.display = 'flex';

    try {
        const response = await fetch('/api/user/statistics');
        const data = await response.json();

        if (response.ok) {
            document.getElementById('total-reports-count').innerText = data.total_reports;
            document.getElementById('vouches-received-count').innerText = data.vouches_received;
            document.getElementById('vouches-given-count').innerText = data.vouches_given;
            document.getElementById('reports-resolved-count').innerText = data.total_resolved;
        }
    } catch (err) {
        console.error("Stats fetch failed:", err);
    }
}
// Function to close the overlay
function closeStats() {
    document.getElementById('statsDashboardOverlay').style.display = 'none';
}

// Close when clicking the blurred background
document.addEventListener('click', (e) => {
    const overlay = document.getElementById('statsDashboardOverlay');
    if (e.target === overlay) {
        closeStats();
    }
});