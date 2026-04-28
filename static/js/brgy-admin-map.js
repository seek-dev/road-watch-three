/**
 * 1. GLOBAL STATE & CONFIG
 */
let currentActiveReport = null;
let sessionUserId = null; 
let allMapMarkers = []; 
let mapInstance = null; 
let current_report_id = null;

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
        const response = await fetch('/get_all_reports_feed/brgy');
        const reports = await response.json();

        allMapMarkers.forEach(m => mapInstance.removeLayer(m));
        allMapMarkers = [];

        reports.forEach(report => {
            // Added condition: Only show if report is NOT Rejected
            if (report.latitude && report.longitude && report.status !== 'Rejected') {
                const marker = L.marker([report.latitude, report.longitude], { 
                    icon: createHazardIcon(report) 
                }).addTo(mapInstance);

                marker.reportData = report; 
                allMapMarkers.push(marker);
                marker.on('click', () => openHazardDetail(report));
            }
        });
    } catch (error) { console.error("Error loading reports:", error); }
}

function filterMapMarkers(filterType) {
    allMapMarkers.forEach(marker => {
        const report = marker.reportData;
        let show = false;

        if (filterType === 'All') show = true;
        else if (filterType === 'Pavement') show = (report.type === 'Pavement');
        else if (filterType === 'Weather') show = (report.type === 'Weather');
        else if (filterType === 'Drainage') show = (report.type === 'Drainage');
        else if (filterType === 'Traffic') show = (report.type === 'Traffic');
        else if (filterType === 'Obstruction') show = (report.type === 'Obstruction');
        else if (filterType === 'Pending') show = (report.status === 'Pending');
        else if (filterType === 'Ongoing') show = (report.status === 'Ongoing' || report.status === 'Assigned');
        else if (filterType === 'Resolved') show = (report.status === 'Resolved');

        if (show) {
            if (!mapInstance.hasLayer(marker)) marker.addTo(mapInstance);
        } else {
            if (mapInstance.hasLayer(marker)) mapInstance.removeLayer(marker);
        }
    });
}


async function loadDashboardFeed(filterType = 'All') {
    try {
        const response = await fetch('/get_all_reports_feed/brgy');
        const reports = await response.json();

        // Check the console (F12) to see if 'photo_path_report' has data
        console.log("Reports Data Received:"); 
        console.table(reports); 

        const containers = {
            ongoing: document.getElementById('ongoing-list'),
            assigned: document.getElementById('ongoing-list'),
            resolved: document.getElementById('resolved-list'),
            pending: document.getElementById('pending-list')
        };

        Object.values(containers).forEach(c => { if(c) c.innerHTML = ''; });

        reports.forEach(report => {
            if (filterType !== 'All' && report.type !== filterType) return;

            // HANDLE THE PHOTO PATH
            let imageSrc = '/static/assets/warning-icon.png';
            
            // Check nested photo_path_report
            if (report.photo_path_report && report.photo_path_report.length > 0) {
                // Ensure we handle both local paths and full Cloudinary URLs
                const rawPath = report.photo_path_report[0].path;
                imageSrc = rawPath;
            }

            const reportData = JSON.stringify(report).replace(/"/g, '&quot;');
            const statusKey = report.status.toLowerCase();

            const cardHTML = `
                <div class="hazard-card" onclick="openHazardDetail(${reportData})">
                    <div class="card-img-wrapper">
                        <img src="${imageSrc}" class="card-img" 
                             onerror="this.src='/static/assets/warning-icon.png'"
                             alt="Report Image">
                    </div>
                    <div class="card-text">
                        <span class="card-type">${report.title ? report.title.toUpperCase() : 'HAZARD'}</span>
                        <span class="badge ${statusKey}">${report.status}</span>
                        <p class="card-loc">${report.landmark || report.barangay || 'Unknown Loc'}</p>
                    </div>
                    <i class="fa-solid fa-chevron-right arrow"></i>
                </div>
            `;

            if (containers[statusKey]) {
                containers[statusKey].insertAdjacentHTML('beforeend', cardHTML);
            }
        });
    } catch (error) {
        console.error("Feed Error:", error);
    }
}



// Global variable to hold paths so changePhoto can access them
let currentReportPhotos = [];

function openHazardDetail(report) {
    current_report_id = report.report_id || report.id;
    document.body.classList.add('show-report');

    // 2. Handle User Info (Using the explicit relationship key from your join)
    const reporterData = report['users_info!reports_user_id_fkey'] || report.users_info;
    if (reporterData) {
        const fullName = `${reporterData.first_name} ${reporterData.last_name}`;
        document.getElementById('report-author').innerText = fullName;
    } else {
        document.getElementById('report-author').innerText = 'Anonymous';
    }

    // 3. Update Text Fields
    document.getElementById('report-id').innerText = report.report_id || 'N/A';
    document.getElementById('report-title').innerText = (report.title || 'HAZARD').toUpperCase();
    document.getElementById('report-type').innerText = report.type || 'General';
    document.getElementById('report-status').innerText = report.status || 'Unknown';
    document.getElementById('report-date').innerText = report.submitted_at ? report.submitted_at.split('T')[0] : 'N/A';
    document.getElementById('report-location').innerText = `${report.street || ''}, ${report.barangay || ''}`;
    document.getElementById('report-description').innerText = report.description || 'No description provided.';

    // 4. Update Photos (Main and 3 Thumbs)
    const mainPhoto = document.getElementById('main-report-photo');
    const thumbDivs = document.querySelectorAll('#photo-selector-container .thumb');
    
    currentReportPhotos = [];
    
    // Reset thumbnails
    thumbDivs.forEach(div => {
        div.style.display = 'none';
        div.innerHTML = ''; 
        div.classList.remove('active');
    });

    if (report.photo_path_report && report.photo_path_report.length > 0) {
        currentReportPhotos = report.photo_path_report.map(p => p.path);
        mainPhoto.src = currentReportPhotos[0];

        // Map actual images into the 3 PIC divs
        currentReportPhotos.forEach((path, index) => {
            if (index < 3) {
                thumbDivs[index].style.display = 'block';
                thumbDivs[index].innerHTML = `<img src="${path}" style="width:100%; height:100%; object-fit:cover;">`;
                if (index === 0) thumbDivs[0].classList.add('active');
            }
        });
    } else {
        mainPhoto.src = '/static/assets/warning-icon.png';
    }

    // 5. Handle Vouches (Using nested join data)
    document.getElementById('vouch-count').innerText = report.vouch_count || 0;
    const vouchListContainer = document.getElementById('vouch-list');
    vouchListContainer.innerHTML = ''; 

    const vouches = report.report_vouches || report.vouches;

    if (vouches && vouches.length > 0) {
        vouches.forEach(v => {
            // Get user data from the nested users_info join
            const user = v.users_info || {};
            const fName = user.first_name || 'User';
            const lName = user.last_name || '';
            const initials = (fName[0] + (lName[0] || '')).toUpperCase();

            const vouchHTML = `
                <div class="vouch-item">
                    <div class="vouch-avatar">${initials}</div>
                    <div class="vouch-info">
                        <span class="vouch-name">${fName} ${lName}</span>
                        ${v.comment ? `<span class="vouch-comment" style="font-style:italic;">${v.comment}</span>` : ''}
                        <span class="vouch-time">${v.date_vouched ? v.date_vouched.split('T')[0] : (v.time_ago || '')}</span>
                    </div>
                </div>`;
            vouchListContainer.insertAdjacentHTML('beforeend', vouchHTML);
        });
    } else {
        vouchListContainer.innerHTML = '<p style="text-align:center; opacity:0.5; padding-top: 10px;">No vouches yet.</p>';
    }
}


function changePhoto(index) {
    const mainPhoto = document.getElementById('main-report-photo');
    const thumbDivs = document.querySelectorAll('#photo-selector-container .thumb');

    if (currentReportPhotos[index]) {
        mainPhoto.src = currentReportPhotos[index];
        
        // Update selection UI
        thumbDivs.forEach(t => t.classList.remove('active'));
        if(thumbDivs[index]) thumbDivs[index].classList.add('active');
    }
}

document.getElementById('close-detail-btn').onclick = function() {
    document.body.classList.remove('show-report');
    current_report_id = null;
};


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


window.moveCarousel = (direction) => {
    const container = document.getElementById('carousel-container');
    if (container) container.scrollBy({ left: direction * 350, behavior: 'smooth' });
};

document.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => {
        console.log("Loading initial dashboard feed...");
        loadDashboardFeed('All');
    }, 500);
    setTimeout(() => { 
        if (typeof map !== 'undefined') {
            loadReportsOnMap(map); 
        }
    }, 500);


    
    

    // Filter Chips
    document.querySelectorAll('.filter-btn').forEach(button => {
        button.addEventListener('click', () => {
            document.querySelectorAll('.filter-btn').forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');
            filterMapMarkers(button.getAttribute('data-filter'));
        });
    });

    
});
