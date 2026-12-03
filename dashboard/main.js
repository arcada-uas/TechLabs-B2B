// Patient dashboard: vital signs, ECG, journal, patient info, report and images.
// Live sync (polling, journal locks, new runs) is in sync.js.
"use strict";

const simId = new URLSearchParams(location.search).get("id");
const journalArea = document.getElementById("journal");
const journalSelect = document.getElementById("journal-dropdown");

// Gauge element id => key in the case's base_values
const GAUGES = {
    "hr-value": "hr",
    "spo2-value": "spo2",
    "nibp-value-high": "nibp_high",
    "nibp-value-low": "nibp_low",
    "glucose-value": "gluc",
    "temp-value": "bt",
};

// Reference material per profession
const MATERIAL_LINKS = {
    nurse_notes: "https://yhteistyotilat.fi/wiki08/display/FLKJ1",
    ergo_notes: "https://asta.aspa.fi/",
    phys_notes: "https://www.kuntaliitto.fi/julkaisut/2018/1892-fysioterapianimikkeisto-nomenklatur-fysioterapi",
};

let me = null;
let caseData = null;
let currentJournal = journalSelect.value;
let heartRate = 0;
let images = [];
let imageIndex = 0;

function goToList() {
    location.href = "../simulations/";
}

/** Show a value on a gauge, unless a teacher is typing in that gauge right now. */
function setGauge(id, value) {
    const gauge = document.getElementById(id);
    if (!gauge) {
        return;
    }
    if (document.activeElement !== gauge) {
        gauge.value = value;
    }
    if (id === "hr-value") {
        heartRate = Number(value) || 0;
    }
}

async function init() {
    if (!/^\d+$/.test(simId ?? "")) {
        goToList();
        return;
    }
    let sim;
    try {
        [me, sim] = await Promise.all([getMe(), api(`simulations/${simId}`)]);
    } catch (e) {
        // Not joined with the passphrase (403) or deleted (404): back to the list
        if (e.status === 403 || e.status === 404) {
            goToList();
            return;
        }
        document.getElementById("journal-status").textContent = "Loading failed: " + e.message;
        return;
    }
    caseData = sim.case;
    document.title = `${sim.name} · Medical Dashboard`;

    // Gauges and new runs are teacher-controlled
    document.querySelectorAll(".gauge").forEach(gauge => {
        gauge.readOnly = !me.is_staff;
        if (me.is_staff) {
            gauge.addEventListener("change", () => {
                setGauge(gauge.id, gauge.value);
                saveVital(gauge.id, gauge.value);
            });
        }
    });
    const newRunBtn = document.getElementById("new-run-btn");
    newRunBtn.hidden = !me.is_staff;
    newRunBtn.addEventListener("click", startNewRun);

    startSync();
}

// ---- Journal toolbar ---------------------------------------------------------

journalSelect.addEventListener("change", () => {
    currentJournal = journalSelect.value;
    showJournal();
});

const timestampBtn = document.getElementById("timestamp-btn");
// Keep the journal focused (and its lock) when the button is pressed
timestampBtn.addEventListener("mousedown", e => e.preventDefault());
timestampBtn.addEventListener("click", () => {
    const pad = n => String(n).padStart(2, "0");
    const now = new Date();
    insertIntoJournal(`· ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())} - `);
});

document.getElementById("material-btn").addEventListener("click", () => {
    window.open(MATERIAL_LINKS[currentJournal], "_blank", "noopener");
});

// ---- Popups ------------------------------------------------------------------

const popup = document.querySelector(".popup");
const popupTitle = document.getElementById("popup-title");
const popupContent = document.getElementById("popup-content");
const dashboard = document.querySelector(".dashboard");
const imageOverlay = document.getElementById("image-overlay-div");

function openPopup(title, html) {
    popup.style.display = "block";
    dashboard.style.opacity = "0.5";
    dashboard.style.filter = "blur(4px)";
    popupTitle.textContent = title;
    popupContent.innerHTML = html;
}

function closePopup() {
    popup.style.display = "none";
    dashboard.style.opacity = "1";
    dashboard.style.filter = "none";
    popupTitle.textContent = "";
    popupContent.innerHTML = "";
}

function openUserPopup() {
    if (!caseData) {
        return;
    }
    openPopup("Patient Information", `
        <div id="popup-content-user">
            <div id="patient-text-area">
                <p id="patient-text">${escapeHtml(caseData.ai_summary)}</p>
                <p id="ai-notice-text">AI can make mistakes, including about people, so double check it.
                    <a href="https://tietosuoja.fi/en/ai-systems-and-data-protection" target="_blank" rel="noopener">Your privacy and AI</a></p>
            </div>
            <div id="patient-info">
                <img src="user_icon.png" alt="Image of patient">
                <h3 id="patient-name">${escapeHtml(caseData.patient_name)}</h3>
                <p id="patient-id">${escapeHtml(caseData.patient_id)}</p>
                <p id="patient-problem">${escapeHtml(caseData.base_problem)}</p>
            </div>
        </div>`);
}

function openReportPopup() {
    if (!caseData) {
        return;
    }
    const tile = (title, text) => `
        <div class="report-tile">
            <h3 class="report-title">${title}</h3>
            <p class="report-text">${escapeHtml(text)}</p>
        </div>`;
    openPopup("Patient Report", `
        <div id="popup-content-report">
            ${tile("Current Status / Anamnesis", caseData.start_point)}
            ${tile("Medication list", caseData.medication_list)}
            ${tile("Lab samples", caseData.lab_samples)}
            ${tile("Learning goals", caseData.learning_goals)}
        </div>`);
}

// ---- Images ------------------------------------------------------------------

async function openImagePopup() {
    try {
        images = (await api(`rooms/${simId}/images`)).images;
    } catch (e) {
        images = [];
    }
    imageIndex = 0;

    let html = "";
    if (me?.is_staff) {
        html += `
            <div id="image-upload">
                <label for="upload">Upload an image: </label>
                <input type="file" id="upload" accept="image/png,image/jpeg,image/gif,image/webp">
                <button id="upload-image" type="button">Upload</button>
                <p id="upload-response"></p>
            </div>`;
    }
    html += images.length === 0
        ? `<p class="empty-state">No images yet</p>`
        : `<div id="image-gallery">
               <img class="arrow" id="backward-arrow" src="arrow_icon.png" alt="Previous image">
               <img id="displayed-image" src="${escapeHtml(images[0])}" alt="">
               <img class="arrow" id="forward-arrow" src="arrow_icon.png" alt="Next image">
           </div>`;
    openPopup("Image Gallery", html);
}

async function uploadImage() {
    const file = document.getElementById("upload").files[0];
    if (!file) {
        document.getElementById("upload-response").textContent = "Choose an image first.";
        return;
    }
    const form = new FormData();
    form.append("file", file);
    try {
        await api(`rooms/${simId}/images`, { method: "POST", form });
        await openImagePopup();
        document.getElementById("upload-response").textContent = "Image uploaded";
    } catch (e) {
        document.getElementById("upload-response").textContent = "Upload failed: " + e.message;
    }
}

function showImage(step) {
    imageIndex = (imageIndex + step + images.length) % images.length;
    document.getElementById("displayed-image").src = images[imageIndex];
}

// ---- Events ------------------------------------------------------------------

document.getElementById("call_icon").addEventListener("click", () => {
    window.location.href = "msteams:";
});
document.getElementById("picture_icon").addEventListener("click", openImagePopup);
document.getElementById("user_icon").addEventListener("click", openUserPopup);
document.getElementById("report_icon").addEventListener("click", openReportPopup);
document.getElementById("popup-exit-icon").addEventListener("click", closePopup);

document.addEventListener("click", (e) => {
    switch (e.target.id) {
        case "backward-arrow": showImage(-1); break;
        case "forward-arrow": showImage(1); break;
        case "upload-image": uploadImage(); break;
        case "displayed-image":
            imageOverlay.style.display = "flex";
            document.getElementById("image-overlay").src = e.target.src;
            break;
        case "image-overlay-div":
        case "image-overlay":
            imageOverlay.style.display = "none";
            break;
    }
});

window.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") {
        return;
    }
    if (imageOverlay.style.display === "flex") {
        imageOverlay.style.display = "none";
    } else if (popup.style.display === "block") {
        closePopup();
    }
});

// ---- ECG ---------------------------------------------------------------------
// A synthetic ECG curve whose speed follows the heart rate gauge.

const canvas = document.getElementById("ecg");
canvas.width = 300;
canvas.height = 150;

const chart = new SmoothieChart({
    millisPerPixel: 6,
    grid: { fillStyle: "#000", strokeStyle: "rgba(0,0,0,0)", lineWidth: 0, verticalSections: 0, millisPerLine: 0 },
    labels: { disabled: true },
});
chart.streamTo(canvas);

const series = new TimeSeries();
chart.addTimeSeries(series, {
    strokeStyle: "#00ff00",
    lineWidth: 2,
    interpolation: "bezier",
    maxValue: 1.5,
    minValue: -0.6,
});

const SAMPLE_RATE = 250;
const DT = 1 / SAMPLE_RATE;
let phase = 0;
let lastTime = performance.now();
let accumulator = 0;
let sampleTime = Date.now();

function animate(now) {
    accumulator += (now - lastTime) / 1000;
    lastTime = now;
    // A heart rate of 0 (or empty) gives a flat line
    const beatDuration = heartRate > 0 ? 60 / heartRate : Infinity;

    while (accumulator >= DT) {
        phase = (phase + DT / beatDuration) % 1;
        series.append(sampleTime, ecg(phase));
        sampleTime += DT * 1000;
        accumulator -= DT;
    }
    requestAnimationFrame(animate);
}
requestAnimationFrame(animate);

/** One heartbeat (P, QRS, T) for t in [0, 1). */
function ecg(t) {
    if (t < 0.12) return 0.15 * Math.sin(Math.PI * t / 0.12);
    if (t < 0.2) return 0;
    if (t < 0.23) return -0.25;
    if (t < 0.25) return 1.2;
    if (t < 0.28) return -0.4;
    if (t < 0.45) return 0;
    if (t < 0.65) return 0.35 * Math.sin(Math.PI * (t - 0.45) / 0.2);
    return 0;
}

init();
