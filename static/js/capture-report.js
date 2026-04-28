import { GoogleGenerativeAI } from "@google/generative-ai";

const API_KEY = "AIzaSyA7c-L9a8FCfNAnCG7GrnGhIdiqMsmlsHM"; 
const genAI = new GoogleGenerativeAI(API_KEY);
const model = genAI.getGenerativeModel({ 
    model: "gemini-1.5-flash",
    safetySettings: [
        { category: "HARM_CATEGORY_HARASSMENT", threshold: "BLOCK_NONE" },
        { category: "HARM_CATEGORY_HATE_SPEECH", threshold: "BLOCK_NONE" },
        { category: "HARM_CATEGORY_SEXUALLY_EXPLICIT", threshold: "BLOCK_NONE" },
        { category: "HARM_CATEGORY_DANGEROUS_CONTENT", threshold: "BLOCK_NONE" },
    ]
});

const cam = document.getElementById("cam");
const mainBtn = document.getElementById("mainBtn");
const cancelBtn = document.getElementById("cancelBtn");
const tracker = document.getElementById("tracker");
const idleMsg = document.getElementById("idleMsg");
const resultBox = document.getElementById("resultBox");
const overlay = document.getElementById("loadingOverlay");

let isRunning = false;
let centerYaw = null;
let currentZone = null;
let captured = { left: false, center: false, right: false };
let aiPromise = null;

mainBtn.onclick = () => {
    if(!isRunning) startCam();
    else capturePhoto();
};

cancelBtn.onclick = () => {
    if (cam.srcObject) {
        cam.srcObject.getTracks().forEach(track => track.stop());
    }
    window.location.href = "/dashboard/citizen";
};

async function startCam() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ 
            video: { facingMode: "environment" } 
        });
        cam.srcObject = stream;
        window.addEventListener("deviceorientation", handleMotion);
        isRunning = true;
        mainBtn.innerText = "Capture";
        mainBtn.disabled = true;
        cancelBtn.style.display = "inline-block";
    } catch (err) {
        alert("Permissions required for camera and orientation.");
    }
}

function handleMotion(e) {
    if (centerYaw === null) centerYaw = e.alpha;
    let diff = e.alpha - centerYaw;
    if (diff > 180) diff -= 360; if (diff < -180) diff += 360;

    tracker.style.left = (50 + diff * 2) + "%";
    
    let zone = null;
    if (diff < -15) zone = "left";
    else if (Math.abs(diff) < 6) zone = "center";
    else if (diff > 15) zone = "right";

    document.querySelectorAll(".node").forEach(n => n.classList.remove("active"));
    if(zone) {
        document.getElementById(zone).classList.add("active");
        currentZone = zone;
        if(!captured[zone]) mainBtn.disabled = false;
    } else {
        mainBtn.disabled = true;
    }
}

async function capturePhoto() {
    if(!currentZone || captured[currentZone]) return;

    const canvas = document.createElement("canvas");
    canvas.width = cam.videoWidth; canvas.height = cam.videoHeight;
    canvas.getContext("2d").drawImage(cam, 0, 0);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.7);

    document.getElementById(currentZone + "Box").innerHTML = `<img src="${dataUrl}">`;
    document.getElementById(currentZone).classList.add("done");
    captured[currentZone] = true;

    const count = Object.values(captured).filter(v => v).length;

    if (count === 1) {
        aiPromise = runAIEvaluation(dataUrl);
    }

    if (count === 3) {
        mainBtn.disabled = true;
        overlay.style.display = "flex";
        const aiResult = await aiPromise;
        if (aiResult) sendToPython(aiResult, dataUrl);
    }
}

async function runAIEvaluation(base64Image) {
    idleMsg.innerText = "🔄 Gemini Evaluating Hazard...";
    try {
        // Updated prompt to include TYPE based on your checkbox list
        const prompt = `Act as a Road Safety Expert. Evaluate this hazard.
            Return ONLY in this format: 
            TITLE: [name] | DESC: [1 sentence] | SEV: [score 1-10] | TYPE: [Pavement/Weather/Drainage/Traffic/Obstruction]`;

        const result = await model.generateContent([
            prompt, 
            { inlineData: { data: base64Image.split(',')[1], mimeType: "image/jpeg" } }
        ]);
        
        const text = result.response.text();
        const parts = text.split('|');

        // Extracting data for UI
        const title = parts[0].replace("TITLE:", "").trim();
        const severity = parts[2].replace("SEV:", "").trim();
        const category = parts[3].replace("TYPE:", "").trim();

        idleMsg.style.display = "none";
        resultBox.style.display = "block";
        document.getElementById("resTitle").innerText = title;
        document.getElementById("resSev").innerText = severity + "/10";

        // Auto-select the checkbox or dropdown based on AI category
        // Assuming your input ID is 'hazard_type'
        const typeEl = document.getElementById("hazard_type");
        if(typeEl) typeEl.value = category; 

        return text;
    } catch (err) {
        console.error(err);
        return null;
    }
}

async function sendToPython(aiText, base64Image) {
    const parts = aiText.split('|');
    
    // Extract data carefully based on the new format:
    // TITLE: [0] | DESC: [1] | SEV: [2] | TYPE: [3]
    const auditData = {
        title: parts[0].replace("TITLE:", "").trim(),
        desc: parts[1].replace("DESC:", "").trim(),
        // We clean the severity to be just a number (e.g., "8" instead of "8/10")
        sev: parts[2].replace(/SEV:|SEVERITY:|\/10/gi, "").trim(),
        // New: Capture the category/type
        type: parts[3] ? parts[3].replace("TYPE:", "").trim() : "Other"
    };

    // Store the image for the form preview
    sessionStorage.setItem('pending_hazard_image', base64Image);

    try {
        await fetch('/api/store-audit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(auditData)
        });

        // Redirect to the form
        window.location.href = "/dashboard/citizen?audit=ready#view-reporting-form";
    } catch (err) {
        console.error("Error storing audit data:", err);
    }
}