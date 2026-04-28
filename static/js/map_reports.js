/**
 * 1. GLOBAL STATE & CONFIG
 */
let currentActiveReport = null;
let sessionUserId = null; 
let allMapMarkers = []; 
let mapInstance = null; 

const hazardConfig = {
    statusColors: {
        "Pending": "#ff4d4d",
        "Ongoing": "#ffcc00",
        "Resolved": "#00ffcc"
    },
    typeIcons: {
        "Pavement": "🕳️",
        "Weather": "⛈️",
        "Drainage": "💧",
        "Traffic": "🚦",
        "Obstruction": "🚧",
        "Other": "⚠️"
    }
};

/**
 * 2. UI HELPERS
 */
function updateSeverityIcons(score) {
    const severityScore = document.getElementById('report-severity-score');
    if (severityScore) severityScore.innerText = `Severity: ${score}/10`;
    
    const iconBar = document.getElementById('icon-bar');
    if (!iconBar) return;

    iconBar.innerHTML = ''; 
    const maxIcons = 5;
    const activeScore = Math.min(Math.round(score/2 || 0), maxIcons);

    for (let i = 1; i <= maxIcons; i++) {
        const isActive = i <= activeScore;
        const filterStyle = isActive ? "none" : "grayscale(1)";
        const opacityStyle = isActive ? "1" : "0.2";

        iconBar.innerHTML += `
            <img src="/static/assets/warning-icon.png" 
                 alt="warning" 
                 style="width: 16px; height: 16px; filter: ${filterStyle}; opacity: ${opacityStyle}; object-fit: contain;">`;
    }
}

function createHazardIcon(report) {
    const color = hazardConfig.statusColors[report.status] || "#888";
    const icon = hazardConfig.typeIcons[report.type] || "⚠️";

    const svgPin = `
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 384 512" style="width: 40px; height: 50px;">
            <path fill="${color}" stroke="#ffffff" stroke-width="10" d="M172.268 501.67C26.97 291.031 0 269.413 0 192 0 85.961 85.961 0 192 0s192 85.961 192 192c0 77.413-26.97 99.031-172.268 309.67-9.535 13.774-29.93 13.773-39.464 0z"/>
            <circle cx="192" cy="192" r="120" fill="white"/>
        </svg>
    `;

    const html = `
        <div class="pin-wrapper" style="position: relative; width: 40px; height: 50px;">
            ${svgPin}
            <div style="position: absolute; top: 7px; left: 0; width: 100%; text-align: center; font-size: 18px; pointer-events: none; display: flex; justify-content: center; align-items: center;">
                ${icon}
            </div>
        </div>
    `;

    return L.divIcon({
        html: html,
        className: 'custom-road-marker',
        iconSize: [40, 50],
        iconAnchor: [20, 50]
    });
}

async function renderVouchesList(report_id) {
    const container = document.querySelector('.vouches-container');
    if (!container) return;

    try {
        const voucheResponse = await fetch(`/get-vouches-details/${report_id}`);
        const vouches = await voucheResponse.json();
        container.innerHTML = ''; 

        if (vouches && vouches.length > 0) {
            container.innerHTML = vouches.map(v => {
                const user = v.users_info || {};
                const fullName = `${user.first_name || ''} ${user.last_name || ''}`.trim() || "Anonymous";
                
                return `
                    <div class="vouch-item">
                        <div class="vouch-user-info">
                            <img src="${user.profile_pic || '/static/assets/profile-icon.png'}" class="vouch-avatar">
                            <span class="vouch-user-name">${fullName}</span>
                        </div>
                        <p class="vouch-comment-text">${v.comment || 'Vouched for this hazard.'}</p>
                    </div>`;
            }).join('');
        } else {
            container.innerHTML = '<p style="color: white; opacity: 0.6; text-align: center; font-size: 13px; margin-top: 20px;">No vouches yet.</p>';
        }
    } catch (error) {
        console.error("Error loading vouches:", error);
    }
}

/**
 * 3. MAIN MAP LOGIC & FILTERING
 */
async function loadReportsOnMap(mapInstanceRef) {
    mapInstance = mapInstanceRef; 
    try {
        const userResp = await fetch('/api/users-info');
        if (userResp.ok) {
            const userData = await userResp.json();
            sessionUserId = userData.user_id;
        }
    } catch (e) { console.log("User not logged in"); }

    try {
        const response = await fetch('/get_all_reports');
        const reports = await response.json();

        allMapMarkers.forEach(m => mapInstance.removeLayer(m));
        allMapMarkers = [];

        reports.forEach(report => {
            if (report.latitude && report.longitude && report.status !== 'Rejected') {
                const marker = L.marker([report.latitude, report.longitude], { 
                    icon: createHazardIcon(report) 
                }).addTo(mapInstance);

                marker.reportData = report; 
                allMapMarkers.push(marker);
                marker.on('click', () => openReportDetail(report));
            }
        });
    } catch (error) { console.error("Error loading reports:", error); }
}

function filterMapMarkers(filterType) {
    allMapMarkers.forEach(marker => {
        const report = marker.reportData;
        let show = false;

        if (filterType === 'all') show = true;
        else if (filterType === 'my-reports') show = (report.user_id === sessionUserId);
        else if (filterType === 'pending') show = (report.status === 'Pending');
        else if (filterType === 'ongoing') show = (report.status === 'Ongoing' || report.status === 'Assigned');
        else if (filterType === 'resolved') show = (report.status === 'Resolved');

        if (show) {
            if (!mapInstance.hasLayer(marker)) marker.addTo(mapInstance);
        } else {
            if (mapInstance.hasLayer(marker)) mapInstance.removeLayer(marker);
        }
    });
}


async function loadAllReports() {
    const mainFeed = document.getElementById('view-reports-feed');
    if (!mainFeed) return;
    
    try {
        const response = await fetch('/get_all_reports_feed');
        const reports = await response.json();
        mainFeed.innerHTML = ''; 

        // Status color mapping
        const statusColors = {
            "Pending": "#ff4d4d",
            "Ongoing": "#ffcc00",
            "Resolved": "#00ffcc",
            "Assigned": "#888"
        };

        const groupedByBrgy = reports.reduce((acc, report) => {
            if (!acc[report.barangay]) acc[report.barangay] = [];
            acc[report.barangay].push(report);
            return acc;
        }, {});

        for (const barangayName in groupedByBrgy) {
            let rowHTML = `<div class="reports-feed-container-row"><h2 class="brgy-title">${barangayName}</h2><div class="report-columns-container">`;
            
            groupedByBrgy[barangayName].forEach(report => {
                const photos = report.photo_path_report;
                const imageSrc = (photos && photos.length > 0) 
                    ? photos[0].path  
                    : '/static/assets/warning-icon.png';
                
                // Determine border color
                const borderColor = statusColors[report.status] || "#888";
                
                const reportData = JSON.stringify(report).replace(/"/g, '&quot;');

                rowHTML += `
                    <div class="report-detail-container-bottom-sheet-column" 
                         onclick="openReportDetail(${reportData})" 
                         style="border: 2px solid ${borderColor};">
                        <div class="carousel-container-wrapper">
                            <img src="${imageSrc}" style="width:100%; height:100%; object-fit:cover;">
                        </div>
                        <div class="report-detail-container-bottom-sheet-text">
                            <h3>${report.title}</h3>
                            <p>${report.status} • ${report.severity}/10</p>
                        </div>
                    </div>`;
            });
            rowHTML += `</div></div>`;
            mainFeed.insertAdjacentHTML('beforeend', rowHTML);
        }
    } catch (error) { console.error("Failed to load feed:", error); }
}

async function openReportDetail(report) {
    currentActiveReport = report;
    const rId = report.report_id || report.id;
    
    // Show the container
    const detailContainer = document.getElementById('report-detaile-container');
    if (detailContainer) detailContainer.style.display = 'block';
    
    const updateEl = (id, value) => {
        const el = document.getElementById(id);
        if (el) el.innerText = value || 'N/A';
    };

    updateEl('report-title', report.title);
    updateEl('reporter-name', 'Loading...');

    // Smooth transition on Map
    if (mapInstance && report.latitude) {
        mapInstance.flyTo([report.latitude, report.longitude], 17, { duration: 0.8 });
    }

    try {
        const [detailResp, photoResp] = await Promise.all([
            fetch(`/get_report/${rId}`),
            fetch(`/get_report_photos/${rId}`)
        ]);

        if (detailResp.ok) {
            const r = await detailResp.json();
            updateEl('report-description', r.description);
            updateEl('report-vouch-count', `Vouch: (${r.vouch_count || 0})`);
            updateEl('reporter-name', r.reporter_name);
            updateEl('float-location', r.street || r.barangay);
            updateEl('float-barangay', r.barangay);
            updateEl('float-landmark', r.landmark);
            updateEl('report-category', r.type);
            
            // Update Severity UI
            updateSeverityIcons(r.severity || 0);
            renderVouchesList(rId);

            // Vouch Visibility Logic
            const vouchBar = document.getElementById('add-vouch-btn-container');
            const hasVouched = await (await fetch(`/have-user-vouched/${rId}`)).json();

            if (vouchBar) {
                if (r.user_id === sessionUserId || hasVouched === true) {
                    vouchBar.style.display = 'none';
                } else {
                    vouchBar.style.display = 'flex';
                    toggleCommentInput(true);
                }
            }
        }

        if (photoResp.ok) {
            const photos = await photoResp.json();
            const track = document.getElementById('detail-carousel-track');
            if (track) {
                track.innerHTML = photos.length > 0 ? photos.map(p => `
                    
                    <div class="carousel-slide" style="background-image: url('${p.path}'); background-size: cover;"></div>
                `).join('') : '<div class="carousel-slide">No Photos</div>';
            }
        }
    } catch (err) { console.error('Detail load error:', err); }
}

/**
 * 5. VOUCH SUBMISSION & TOGGLE
 */
function toggleCommentInput(forceClose = false) {
    const commentContainer = document.getElementById('add-vouch-comment-container');
    const contentWrapper = document.querySelector('.vouch-content-wrapper');
    if (!commentContainer) return;

    if (forceClose) {
        commentContainer.style.display = 'none';
        if (contentWrapper) contentWrapper.style.display = 'flex';
    } else {
        const isHidden = commentContainer.style.display === 'none' || commentContainer.style.display === '';
        commentContainer.style.display = isHidden ? 'flex' : 'none';
        if (contentWrapper) contentWrapper.style.display = isHidden ? 'none' : 'flex';
        if (isHidden) document.getElementById('vouch-comment-field').focus();
    }
}

async function handleVouchSubmit(event) {
    event.preventDefault();
    if (!currentActiveReport) return;

    const rId = currentActiveReport.report_id || currentActiveReport.id;
    const commentInput = document.getElementById('vouch-comment-field');
    const submitBtn = document.getElementById('submit-vouch-btn');
    const vouchBar = document.getElementById('add-vouch-btn-container');

    if (submitBtn) submitBtn.disabled = true;

    try {
        const response = await fetch('/vouch_report', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ report_id: rId, comment: commentInput.value })
        });

        if (response.ok) {
            commentInput.value = '';
            if (vouchBar) vouchBar.style.display = 'none';
            
            const freshResp = await fetch(`/get_report/${rId}`);
            if (freshResp.ok) {
                const r = await freshResp.json();
                const vCount = document.getElementById('report-vouch-count');
                if (vCount) vCount.innerText = `Vouch: (${r.vouch_count || 0})`;
                renderVouchesList(rId);
            }
        } else {
            const errorData = await response.json();
            alert(errorData.error || "Failed to submit vouch.");
            if (submitBtn) submitBtn.disabled = false;
        }
    } catch (err) { 
        console.error("Submit error:", err); 
        if (submitBtn) submitBtn.disabled = false;
    }
}

/**
 * 6. INIT & WINDOW GLOBALS
 */
window.closeReportCard = () => {
    const el = document.getElementById('report-detaile-container');
    if (el) el.style.display = 'none';
};

window.moveCarousel = (direction) => {
    const container = document.getElementById('carousel-container');
    if (container) container.scrollBy({ left: direction * 350, behavior: 'smooth' });
};

document.addEventListener('DOMContentLoaded', () => {
    // Map Init
    setTimeout(() => { if (typeof map !== 'undefined') loadReportsOnMap(map); }, 1000);

    // Filter Chips
    document.querySelectorAll('.filter-chip').forEach(button => {
        button.addEventListener('click', () => {
            document.querySelectorAll('.filter-chip').forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');
            filterMapMarkers(button.getAttribute('data-filter'));
        });
    });

    loadAllReports();
});

