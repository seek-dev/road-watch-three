let currentActiveReport = null;
let sessionUserId = null; 
let allMapMarkers = []; 
let mapInstance = null; 

const hazardConfig = {
    statusColors: {
        "Pending": "#ff4d4d",
        "Assigned": "#3b82f6",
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

async function loadReportsOnMap(mapInstanceRef) {
    mapInstance = mapInstanceRef; 
    try {
        const userResp = await fetch('/api/users-info');
        if (userResp.ok) {
            const userData = await userResp.json();
            sessionUserId = userData.user_id;
        }
    } catch (e) { return; }

    try {
        const response = await fetch('/get_all_reports/Field-Officer');
        const reports = await response.json();

        allMapMarkers.forEach(m => mapInstance.removeLayer(m));
        allMapMarkers = [];

        reports.forEach(report => {
            if (report.latitude && report.longitude && 
                report.status !== 'Rejected' && 
                report.assigned_officer_id === sessionUserId) {
                
                const marker = L.marker([report.latitude, report.longitude], { 
                    icon: createHazardIcon(report) 
                }).addTo(mapInstance);

                marker.reportData = report; 
                allMapMarkers.push(marker);
                marker.on('click', function(e) {
                currentReportCoords = {
                    lat: report.latitude, 
                    lng: report.longitude
                };
                openReportDetail(report); 
            });
            }
        });
    } catch (error) { console.error(error); }
}

function filterMapMarkers(filterType) {
    allMapMarkers.forEach(marker => {
        const report = marker.reportData;
        let show = false;

        if (filterType === 'all') show = true;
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
let current_report_id = null;
let currentActiveStatus = "";
let currentReporterName = "";
async function openReportDetail(report) {
    
    currentActiveReport = report;
    const rId = report.report_id || report.id;
    current_report_id = rId;
    currentActiveStatus = report.status;

    const cameraTab = document.getElementById('tab-camera');
    
    if (report.status === "Resolved") {
        cameraTab.style.display = "none";
    } else {
        cameraTab.style.display = "block"; 
    }
    
    const detailContainer = document.getElementById('report-detaile-container');
    if (detailContainer) detailContainer.style.display = 'block';
    
    const updateEl = (id, value) => {
        const el = document.getElementById(id);
        if (el) el.innerText = value || 'N/A';
    };

    updateEl('report-title', report.title);
    updateEl('reporter-name', 'Loading...');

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
            updateSeverityIcons(r.severity || 0);
            renderVouchesList(rId);
            currentReporterName = r.reporter_name;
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
    } catch (err) { console.error(err); }
}

window.closeReportCard = () => {
    const el = document.getElementById('report-detaile-container');
    if (el) el.style.display = 'none';
};

document.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => { if (typeof map !== 'undefined') loadReportsOnMap(map); }, 1000);

    document.querySelectorAll('.filter-chip').forEach(button => {
        button.addEventListener('click', () => {
            document.querySelectorAll('.filter-chip').forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');
            filterMapMarkers(button.getAttribute('data-filter'));
        });
    });

    loadAllReports();
});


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


function openDirections() {
    if (!currentActiveReport || !currentActiveReport.latitude || !currentActiveReport.longitude) {
        alert("Location data unavailable");
        return;
    }
    
    const lat = currentActiveReport.latitude;
    const lng = currentActiveReport.longitude;
    
    // Detects if user is on mobile to choose between app or web browser
    const url = `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}&travelmode=driving`;
    window.open(url, '_blank');
}
