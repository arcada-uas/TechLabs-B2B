// Simulation list. Students open (or join) simulations; staff also manage cases and simulations.
"use strict";

const $ = id => document.getElementById(id);
const title = $("title");
const message = $("message");
const list = $("list");
const caseForm = $("case-form");
const simulationForm = $("simulation-form");
const backBtn = $("back-btn");
const createCaseBtn = $("create-case-btn");
const createSimulationBtn = $("create-simulation-btn");

const CASE_TEXT_FIELDS = {
    "case-name": "case_name",
    "patient-name": "patient_name",
    "patient-id": "patient_id",
    "base-problem": "base_problem",
    "start-point": "start_point",
    "medication-list": "medication_list",
    "lab-samples": "lab_samples",
    "ai-summary": "ai_summary",
    "learning-goals": "learning_goals",
};
const BASE_VALUE_FIELDS = ["bt", "hr", "gluc", "spo2", "nibp_high", "nibp_low"];

let me = null;
let editingCaseId = null;       // case form: null = create
let simulationCaseId = null;    // simulation form: the case of a new simulation
let editingSimulationId = null; // simulation form: null = create

function showMessage(text, isError = false) {
    message.textContent = text;
    message.classList.toggle("error", isError);
}

/** Show one view: "simulations", "cases", "case-form" or "simulation-form". */
function showView(view, heading) {
    title.textContent = heading;
    list.hidden = view === "case-form" || view === "simulation-form";
    caseForm.hidden = view !== "case-form";
    simulationForm.hidden = view !== "simulation-form";
    backBtn.hidden = view === "simulations";
    createSimulationBtn.hidden = !me.is_staff || view !== "simulations";
    createCaseBtn.hidden = view !== "cases";
    showMessage("");
}

// ---- Simulations -------------------------------------------------------------

async function showSimulations() {
    showView("simulations", "Simulations");
    list.innerHTML = "";
    try {
        const sims = await api("simulations");
        if (sims.length === 0) {
            list.innerHTML = `<p class="empty-state">No simulations yet</p>`;
            return;
        }
        list.innerHTML = sims.map(sim => `
            <div class="row" data-id="${sim.id}" data-joined="${sim.joined}" data-name="${escapeHtml(sim.name)}">
                <h2 class="row-title">${escapeHtml(sim.name)}</h2>
                <p>${escapeHtml(sim.case.case_name)}</p>
                ${me.is_staff ? `<button type="button" class="edit">Edit</button>
                                 <button type="button" class="delete">Delete</button>` : ""}
            </div>`).join("");
    } catch (e) {
        showMessage("Loading the simulations failed: " + e.message, true);
    }
}

function openSimulation(id) {
    location.href = `../dashboard/?id=${encodeURIComponent(id)}`;
}

/** Students join once with the passphrase; staff and joined students go straight in. */
function joinOrOpen(row) {
    if (row.dataset.joined === "true") {
        openSimulation(row.dataset.id);
        return;
    }
    const dialog = $("join-dialog");
    $("join-title").textContent = `Enter the passphrase for ${row.dataset.name}`;
    $("join-passphrase").value = "";
    $("join-error").textContent = "";
    dialog.dataset.id = row.dataset.id;
    dialog.showModal();
}

$("join-dialog").addEventListener("submit", async (e) => {
    e.preventDefault();
    const dialog = $("join-dialog");
    try {
        await api(`simulations/${dialog.dataset.id}/join`, {
            method: "POST",
            body: { passphrase: $("join-passphrase").value },
        });
        openSimulation(dialog.dataset.id);
    } catch (err) {
        $("join-error").textContent = err.status === 403 ? "Wrong passphrase" : "Joining failed: " + err.message;
    }
});

async function showSimulationForm({ caseId = null, simulationId = null }) {
    editingSimulationId = simulationId;
    simulationCaseId = caseId;
    simulationForm.reset();
    $("case-information").innerHTML = "";
    showView("simulation-form", simulationId ? "Edit simulation" : "Create a new simulation");
    $("simulation-submit").textContent = simulationId ? "Save simulation" : "Create simulation";
    try {
        if (simulationId) {
            const sim = await api(`simulations/${simulationId}`);
            $("sim-name").value = sim.name;
            $("sim-passphrase").value = sim.passphrase ?? "";
            showCaseInformation(sim.case);
        } else {
            $("sim-passphrase").value = "beds2bytes";
            showCaseInformation(await api(`cases/${caseId}`));
        }
    } catch (e) {
        showMessage("Loading failed: " + e.message, true);
    }
}

function showCaseInformation(c) {
    $("case-information").innerHTML = `
        <p><strong>${escapeHtml(c.case_name)}</strong></p>
        <p>${escapeHtml(c.patient_name)} (${escapeHtml(c.patient_id)})</p>`;
}

simulationForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const body = { name: $("sim-name").value, passphrase: $("sim-passphrase").value };
    try {
        if (editingSimulationId) {
            await api(`simulations/${editingSimulationId}`, { method: "PATCH", body });
        } else {
            await api("simulations", { method: "POST", body: { ...body, case_id: simulationCaseId } });
        }
        await showSimulations();
        showMessage(editingSimulationId ? "Simulation saved" : "Simulation created");
    } catch (err) {
        showMessage("Saving the simulation failed: " + err.message, true);
    }
});

// ---- Cases -------------------------------------------------------------------

async function showCases() {
    showView("cases", "Choose a case for the simulation");
    list.innerHTML = "";
    try {
        const cases = await api("cases");
        if (cases.length === 0) {
            list.innerHTML = `<p class="empty-state">No cases yet</p>`;
            return;
        }
        list.innerHTML = cases.map(c => `
            <div class="sim" data-id="${c.id}" data-name="${escapeHtml(c.case_name)}">
                <h2 class="row-title">${escapeHtml(c.case_name)}</h2>
                <p>Patient: ${escapeHtml(c.patient_name)}</p>
                <button type="button" class="edit">Edit</button>
                <button type="button" class="delete">Delete</button>
            </div>`).join("");
    } catch (e) {
        showMessage("Loading the cases failed: " + e.message, true);
    }
}

async function showCaseForm(caseId = null) {
    editingCaseId = caseId;
    caseForm.reset();
    showView("case-form", caseId ? "Edit case" : "Create a new case");
    $("case-submit").textContent = caseId ? "Save case" : "Create case";
    if (!caseId) {
        return;
    }
    try {
        const c = await api(`cases/${caseId}`);
        for (const [id, field] of Object.entries(CASE_TEXT_FIELDS)) {
            $(id).value = c[field] ?? "";
        }
        for (const key of BASE_VALUE_FIELDS) {
            $(key).value = c.base_values[key] ?? "";
        }
    } catch (e) {
        showMessage("Loading the case failed: " + e.message, true);
    }
}

caseForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const body = { base_values: {} };
    for (const [id, field] of Object.entries(CASE_TEXT_FIELDS)) {
        body[field] = $(id).value;
    }
    for (const key of BASE_VALUE_FIELDS) {
        body.base_values[key] = $(key).value === "" ? null : Number($(key).value);
    }
    try {
        if (editingCaseId) {
            await api(`cases/${editingCaseId}`, { method: "PATCH", body });
        } else {
            await api("cases", { method: "POST", body });
        }
        await showCases();
        showMessage(editingCaseId ? "Case saved" : "Case created");
    } catch (err) {
        showMessage("Saving the case failed: " + err.message, true);
    }
});

// ---- Deleting ----------------------------------------------------------------

function confirmDelete(text, onConfirm) {
    const dialog = $("confirm-dialog");
    $("confirm-text").textContent = text;
    dialog.onclose = () => {
        if (dialog.returnValue === "ok") {
            onConfirm();
        }
    };
    dialog.returnValue = "";
    dialog.showModal();
}

async function deleteSimulation(id) {
    try {
        await api(`simulations/${id}`, { method: "DELETE" });
        await showSimulations();
        showMessage("Simulation deleted");
    } catch (e) {
        showMessage("Deleting the simulation failed: " + e.message, true);
    }
}

async function deleteCase(id) {
    try {
        await api(`cases/${id}`, { method: "DELETE" });
        await showCases();
        showMessage("Case deleted");
    } catch (e) {
        showMessage("Deleting the case failed: " + e.message, true);
    }
}

// ---- Events ------------------------------------------------------------------

list.addEventListener("click", (e) => {
    const row = e.target.closest(".row, .sim");
    if (!row) {
        return;
    }
    const isSimulation = row.classList.contains("row");
    const id = row.dataset.id;

    if (e.target.classList.contains("delete")) {
        confirmDelete(`Are you sure you want to delete ${row.dataset.name}?`,
            () => isSimulation ? deleteSimulation(id) : deleteCase(id));
    } else if (e.target.classList.contains("edit")) {
        isSimulation ? showSimulationForm({ simulationId: id }) : showCaseForm(id);
    } else {
        isSimulation ? joinOrOpen(row) : showSimulationForm({ caseId: id });
    }
});

document.querySelectorAll(".cancel-dialog").forEach(btn =>
    btn.addEventListener("click", () => btn.closest("dialog").close()));

caseForm.querySelector(".cancel").addEventListener("click", showCases);
simulationForm.querySelector(".cancel").addEventListener("click", () =>
    editingSimulationId ? showSimulations() : showCases());

backBtn.addEventListener("click", () => {
    // Case form → case list → simulation list
    caseForm.hidden ? showSimulations() : showCases();
});
createSimulationBtn.addEventListener("click", showCases);
createCaseBtn.addEventListener("click", () => showCaseForm());

// ---- Start -------------------------------------------------------------------

(async () => {
    try {
        me = await getMe();
    } catch (e) {
        showMessage("Loading failed: " + e.message, true);
        return;
    }
    $("whoami").textContent = `Logged in as ${me.username}${me.is_staff ? " (teacher)" : ""}`;
    showSimulations();
})();
