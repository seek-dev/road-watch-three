let camStream = null;
let centerYaw = null;
let currentZone = "center";
let captured = { left: false, center: false, right: false };
let isProcessingAI = false;
let isHazardValid = false; // Global flag for AI result

const video = document.getElementById('cam-feed');
const captureBtn = document.getElementById('capture-trigger');
const tracker = document.getElementById('tracker-dot');

document.getElementById('report-icon-container').onclick = async () => {
    // 1. UI toggles
    document.getElementById('bottom-sheet').classList.add('expanded');
    document.getElementById('view-reports-feed').style.display = 'none';
    document.getElementById('view-reporting-form').style.display = 'block';

    // 2. Populate Profile Info
    if (typeof cachedProfile !== 'undefined' && cachedProfile) {
        const fullName = [
            cachedProfile.first_name,
            cachedProfile.middle_name,
            cachedProfile.last_name,
            cachedProfile.suffix !== 'N/A' ? cachedProfile.suffix : ''
        ].filter(Boolean).join(' ');

        document.getElementById('form-name').textContent = fullName || 'Citizen User';
        document.getElementById('form-email').textContent = cachedProfile.email || 'No email provided';
        document.getElementById('form-status').textContent = cachedProfile.status || 'Active';
    }

    // 3. Get Coordinates, Check Duplicates, & Reverse Geocode
    const latElement = document.getElementById('form-lat');
    const lngElement = document.getElementById('form-lng');
    const addrElement = document.getElementById('form-address');
    const brgyElement = document.getElementById('form-brgy');

    if (latElement && lngElement) {
        latElement.textContent = "Detecting...";
        lngElement.textContent = "...";
        if (addrElement) addrElement.textContent = "Fetching address...";

        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(
                async (position) => {
                    const lat = position.coords.latitude;
                    const lng = position.coords.longitude;

                    latElement.textContent = lat.toFixed(6);
                    lngElement.textContent = lng.toFixed(6);

                
        try {
            const response = await fetch(`/api/check-duplicates?lat=${lat}&lng=${lng}`);
            const data = await response.json();

            const container = document.getElementById('nearby-reports-container');
            const listDiv = document.getElementById('nearby-list');

            if (data.exists && data.reports.length > 0) {
                listDiv.innerHTML = ''; 
                container.style.display = 'block';

                // 1. Group by Barangay (Same as your main feed)
                const groupedByBrgy = data.reports.reduce((acc, report) => {
                    const brgy = report.barangay || "Nearby";
                    if (!acc[brgy]) acc[brgy] = [];
                    acc[brgy].push(report);
                    return acc;
                }, {});

                // 2. Build HTML using your existing CSS classes
                for (const brgyName in groupedByBrgy) {
                    let rowHTML = `
                        <div class="reports-feed-container-row" style="margin-bottom:15px;">
                            <h2 class="brgy-title" style="font-size:0.9rem; margin-bottom:10px; color: #ffb1ff;">${brgyName}</h2>
                            <div class="report-columns-container" style="display: flex; overflow-x: auto; gap: 10px; padding-bottom:5px;">`;

                    groupedByBrgy[brgyName].forEach(report => {
                        // Use the image_url from backend or fallback
                        const imageSrc = report.image_url || '/static/assets/warning-icon.png';
                        
                        // CRITICAL: Stringify for the onclick handler just like your main feed
                        const reportData = JSON.stringify(report).replace(/"/g, '&quot;');

                        rowHTML += `
                            <div class="report-detail-container-bottom-sheet-column" 
                                onclick="openReportDetail(${reportData})" 
                                style="flex: 0 0 140px; cursor:pointer;">
                                <div class="carousel-container-wrapper" style="height:100px; border-radius:8px; overflow:hidden;">
                                    <img src="${imageSrc}" style="width:100%; height:100%; object-fit:cover;">
                                </div>
                                <div class="report-detail-container-bottom-sheet-text">
                                    <h3 style="font-size:0.8rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${report.hazard_type || report.title}</h3>
                                    <p style="font-size:0.7rem;">ID: ${report.id} • ${report.severity || '?'}/10</p>
                                </div>
                            </div>`;
                    });

                    rowHTML += `</div></div>`;
                    listDiv.insertAdjacentHTML('beforeend', rowHTML);
                }
            } else {
                container.style.display = 'none';
            }
        } catch (error) {
            console.error("Duplicate feed error:", error);
        }

                    // --- REVERSE GEOCODING LOGIC ---
                    try {
                        const response = await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${lat}&lon=${lng}`, {
                            headers: { 'User-Agent': 'RoadWatch-App-V1' }
                        });
                        const data = await response.json();

                        if (data && data.address) {
                            if (addrElement) addrElement.textContent = data.display_name || "Address not found";
                            const brgy = data.address.suburb || data.address.neighbourhood || data.address.village || data.address.quarter || "Not identified";
                            if (brgyElement) brgyElement.textContent = brgy.replace(/Barangay/gi, "").trim();
                        }
                    } catch (err) {
                        console.error("Geocoding error:", err);
                        if (addrElement) addrElement.textContent = "Address unavailable";
                        if (brgyElement) brgyElement.textContent = "Unavailable";
                    }
                },
                (error) => {
                    latElement.textContent = "Error";
                    lngElement.textContent = "Error";
                    if (addrElement) addrElement.textContent = "Location disabled";
                    console.error("Geolocation error:", error.message);
                },
                { enableHighAccuracy: true, timeout: 8000 }
            );
        }
    }

    // 4. Reset reporting state
    centerYaw = null;
    captured = { left: false, center: false, right: false };
    captureBtn.disabled = false;
    captureBtn.innerText = "Capture Center";

    try {
        camStream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: "environment" }
        });
        video.srcObject = camStream;
    } catch (err) {
        alert("Camera access required for reporting.");
    }
};

function handleMotion(e) {
    if (centerYaw === null) return;
    let diff = e.alpha - centerYaw;
    if (diff > 180) diff -= 360; if (diff < -180) diff += 360;
    tracker.style.left = (50 + diff * 2) + "%";
    
    let zone = null;
    if (diff < -20) zone = "left";
    else if (Math.abs(diff) < 8) zone = "center";
    else if (diff > 20) zone = "right";
    
    document.querySelectorAll(".node-dot").forEach(n => n.classList.remove("active"));
    if (zone) {
        document.getElementById(`node-${zone}`).classList.add("active");
        currentZone = zone;
        captureBtn.disabled = captured[zone] || isProcessingAI;
        captureBtn.innerText = captured[zone] ? `${zone.toUpperCase()} Captured` : `Capture ${zone.toUpperCase()}`;
    } else {
        currentZone = null;
        captureBtn.disabled = true;
        captureBtn.innerText = "Tilt Left or Right";
    }
}

captureBtn.onclick = async () => {
    if (isProcessingAI) return;

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth; canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.7);

    if (!captured.center) {
        captured.center = true;
        document.getElementById(`box-center`).innerHTML = `<img src="${dataUrl}">`;
        document.getElementById(`node-center`).classList.add("done");

        window.addEventListener("deviceorientation", (e) => {
            if (centerYaw === null) centerYaw = e.alpha;
            handleMotion(e);
        }, { once: false });

        runAIEvaluation(dataUrl);
    } else if (currentZone && !captured[currentZone]) {
        captured[currentZone] = true;
        document.getElementById(`box-${currentZone}`).innerHTML = `<img src="${dataUrl}">`;
        document.getElementById(`node-${currentZone}`).classList.add("done");
        checkSubmitReadiness();
    }
};

async function runAIEvaluation(base64Image) {
    isProcessingAI = true;
    const loading = document.getElementById("ai-loading");
    const titleBox = document.getElementById("form-title");
    const sevBox = document.getElementById("form-sev");
    const submitBtn = document.getElementById('submit-btn');

    loading.style.display = "block";
    titleBox.innerText = "Analyzing Hazard...";
    titleBox.style.color = "#8c42a2";
    submitBtn.disabled = true;

    try {
        const response = await fetch('/api/analyze-hazard', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ image: base64Image })
        });

        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Server Error");

        loading.style.display = "none";

        if (!data.isValid) {
            isHazardValid = false;
            titleBox.innerText = "Invalid Hazard Detected";
            titleBox.style.color = "#ff4d4d";
            sevBox.innerText = "Please capture a real road hazard.";
        } else {
            isHazardValid = true;
            titleBox.innerText = data.title;
            titleBox.style.color = "#ffb1ff";
            sevBox.innerText = `Type: ${data.type} | Severity: ${data.severity}/10`;
            sevBox.style.color = "#00ffcc";
            titleBox.dataset.type = data.type;
            titleBox.dataset.sev = data.severity;
        }
        checkSubmitReadiness();
    } catch (err) {
        console.error("AI Evaluation Error:", err);
        loading.style.display = "none";
        titleBox.innerText = "Analysis Failed";
        isHazardValid = false;
    } finally {
        isProcessingAI = false;
    }
}

function checkSubmitReadiness() {
    const submitBtn = document.getElementById('submit-btn');
    const allCaptured = captured.left && captured.center && captured.right;

    if (isHazardValid && allCaptured) {
        submitBtn.disabled = false;
        submitBtn.innerText = "Submit Report";
    } else {
        submitBtn.disabled = true;
        if (!isHazardValid) submitBtn.innerText = "Invalid Hazard";
        else if (!allCaptured) submitBtn.innerText = "Capture All 3 Angles";
    }
}

function resetToDefault() {
    if (camStream) {
        camStream.getTracks().forEach(track => track.stop());
        camStream = null;
    }
    video.srcObject = null;
    window.removeEventListener("deviceorientation", handleMotion);
    document.getElementById('view-reporting-form').style.display = 'none';
    document.getElementById('view-reports-feed').style.display = 'block';
    document.getElementById('bottom-sheet').classList.remove('expanded');

    captured = { left: false, center: false, right: false };
    centerYaw = null;
    currentZone = "center";
    isProcessingAI = false;

    ['left', 'center', 'right'].forEach(zone => {
        document.getElementById(`box-${zone}`).innerHTML = `<span class="angle-badge">${zone.toUpperCase()}</span>`;
        document.getElementById(`node-${zone}`).classList.remove('done', 'active');
    });

    document.getElementById('form-title').innerText = "Capture Center image";
    document.getElementById('form-title').style.color = "#ffb1ff";
    document.getElementById('form-sev').innerText = "";
    document.getElementById('submit-btn').disabled = true;
    document.getElementById('submit-btn').innerText = "Submit Report";
    captureBtn.disabled = false;
    captureBtn.innerText = "Capture Center";
}

document.getElementById('cancel-report').onclick = (e) => {
    e.preventDefault();
    resetToDefault();
};

document.getElementById('submit-btn').onclick = async () => {
    const btn = document.getElementById('submit-btn');
    const titleBox = document.getElementById('form-title');
    
    btn.disabled = true;
    btn.innerText = "Submitting...";

    const reportData = {
        title: titleBox.innerText,
        hazard_type: titleBox.dataset.type || "Other",
        severity: titleBox.dataset.sev || "1",
        latitude: document.getElementById('form-lat').innerText,
        longitude: document.getElementById('form-lng').innerText,
        address: document.getElementById('form-address').innerText,
        barangay: document.getElementById('form-brgy').innerText,
        description: document.getElementById('report-caption').value,
        land_mark: document.getElementById('report_landmark').value,
        image_left: document.querySelector('#box-left img')?.src,
        image_center: document.querySelector('#box-center img')?.src,
        image_right: document.querySelector('#box-right img')?.src
    };

    try {
        const response = await fetch('/submit_report', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(reportData)
        });

        if (response.ok) {
            alert("Report submitted successfully!");
            location.reload();
        } else {
            const err = await response.json();
            alert("Error: " + err.message);
            btn.disabled = false;
            btn.innerText = "Submit Report";
        }
    } catch (err) {
        console.error("Submit failed:", err);
        alert("Server error. Please try again.");
        btn.disabled = false;
    }
};

function handleVouch(reportId) {
    if(confirm(`Vouch for Report #${reportId}? This will increase its priority.`)) {
        // Logic to update the vouch count in Supabase
        console.log("Vouching for:", reportId);
        // Example: fetch('/api/vouch', {method:'POST', body: JSON.stringify({id: reportId})})
        alert("Thank you for vouching! This helps the community.");
        resetToDefault(); 
    }
}