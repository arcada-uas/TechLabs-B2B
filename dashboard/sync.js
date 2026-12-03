// Live sync of the simulation run by polling the API every 5 s (the host has no WebSockets).
//
// - Vital signs: staff save a gauge as soon as it changes; everyone sees it on their next poll.
// - Journals: one per profession. The textarea is read-only until clicked; clicking takes the
//   journal's edit lock. Typing is saved 2 s after the last keystroke. The lock is renewed by
//   every poll while the journal is being edited, released when the user clicks elsewhere,
//   and expires on the server 15 s after the last renewal (e.g. if the student drops out).
// - "Start new run" (staff) clears the run; every client then reloads the full state.
//
// Uses from main.js: simId, me, caseData, GAUGES, setGauge(), journalArea, currentJournal, goToList().
"use strict";

const POLL_MS = 5000;
const SAVE_DELAY_MS = 2000;

// What an untouched journal starts with in every run
const JOURNAL_TEMPLATES = {
    nurse_notes: `NURSING DIAGNOSIS

· FinCC Component

· Nursing Diagnosis

· Problem Specification

NURSING INTERVENTIONS

· Target Goal

· Nursing Intervention

· Implementation Details

OUTCOME

· Action Status`,
    phys_notes: `OBSERVATION AND EXAMINATION

· ICF-classification

· Physiotherapeutic Diagnosis

· Functional capacity

PHYSIOTHERAPEUTIC INTERVENTIONS

· Target goal

· Rehabilitation

· Implementation

IMPLEMENTATION AND EVALUATION OF REHABILITATION

· Action status

· Outcome details

· Functional capacity measures`,
    ergo_notes: "",
};

const sync = {
    run: null,          // run number this page shows; null until the first poll
    version: 0,         // last change version received
    journals: { ...JOURNAL_TEMPLATES },
    locks: {},          // journal => {user, mine, expires_in}, from the last poll
    holding: null,      // journal this page holds the edit lock for
    acquiring: null,    // promise while taking a lock
    acquiringJournal: null, // journal the lock is being taken for (the user may already type)
    dirty: false,       // held journal has unsaved typing
    saveTimer: null,
    saving: null,       // promise while a journal save is in flight
    saveState: "",      // "", "editing", "saving", "saved", "error"
    online: true,
    notice: "",         // one-off message, e.g. a new run started (cleared after NOTICE_MS)
    noticeTimer: null,
    pollTimer: null,
    pollChain: Promise.resolve(),
};

// ---- Polling -----------------------------------------------------------------

/** Poll now (polls never overlap); the next one is scheduled POLL_MS after it finishes. */
function poll() {
    sync.pollChain = sync.pollChain.then(doPoll, doPoll);
    return sync.pollChain;
}

async function doPoll() {
    clearTimeout(sync.pollTimer);
    const holdingAtStart = sync.holding;
    const params = new URLSearchParams({ since: sync.version, run: sync.run ?? "" });
    if (sync.holding) {
        params.set("holding", sync.holding);
    }
    try {
        const state = await api(`simulations/${simId}/state?${params}`);
        applyState(state, holdingAtStart);
        sync.online = true;
    } catch (e) {
        if (e.status === 403 || e.status === 404) {
            goToList();
            return;
        }
        sync.online = false;
    }
    renderJournalStatus();
    sync.pollTimer = setTimeout(poll, POLL_MS);
}

function applyState(state, holdingAtStart) {
    if (state.full) {
        const newRun = sync.run !== null && sync.run !== state.run;
        sync.run = state.run;
        // Start from the case's values; the changes below are on top of them
        for (const [id, key] of Object.entries(GAUGES)) {
            setGauge(id, caseData.base_values[key] ?? "");
        }
        sync.journals = { ...JOURNAL_TEMPLATES };
        if (newRun) {
            // A teacher started a new run: drop any edit in progress
            stopEditing();
            setNotice("A new run has started");
        }
    }

    for (const change of state.changes) {
        if (change.key.startsWith("journal:")) {
            const journal = change.key.slice("journal:".length);
            // Don't overwrite what the editor is typing
            if (!isEditing(journal) || (!sync.dirty && !sync.saving)) {
                sync.journals[journal] = change.value;
            }
        } else {
            setGauge(change.key, change.value);
        }
    }
    sync.version = state.version;
    sync.locks = state.locks;

    // The lock ran out on the server (e.g. the connection was down for too long)
    if (sync.holding && sync.holding === holdingAtStart && !state.locks[sync.holding]?.mine) {
        stopEditing();
        setNotice("Editing stopped: the connection was lost");
    }
    renderJournal();
}

// ---- Journal -----------------------------------------------------------------

/** This page holds the journal's lock, or is taking it. */
function isEditing(journal) {
    return journal === sync.holding || journal === sync.acquiringJournal;
}

/** Show the selected journal, unless the user is typing in it. */
function renderJournal() {
    if (isEditing(currentJournal)) {
        if (!sync.dirty && !sync.saving && journalArea.value !== sync.journals[currentJournal]) {
            journalArea.value = sync.journals[currentJournal];
        }
        return;
    }
    if (journalArea.value !== sync.journals[currentJournal]) {
        journalArea.value = sync.journals[currentJournal];
    }
}

function renderJournalStatus() {
    const status = document.getElementById("journal-status");
    const lock = sync.locks[currentJournal];
    let text = "";
    if (!sync.online) {
        text = "Connection lost, retrying…";
    } else if (sync.notice) {
        text = sync.notice;
    } else if (sync.holding === currentJournal) {
        text = { editing: "Editing…", saving: "Saving…", saved: "Saved", error: "Not saved, retrying…" }[sync.saveState] ?? "";
    } else if (lock && !lock.mine) {
        text = `${lock.user} is editing`;
    }
    status.textContent = text;
}

const NOTICE_MS = 8000;

/** Show a one-off message in the journal status for a few seconds ("" clears it). */
function setNotice(text) {
    sync.notice = text;
    clearTimeout(sync.noticeTimer);
    if (text) {
        sync.noticeTimer = setTimeout(() => setNotice(""), NOTICE_MS);
    }
    renderJournalStatus();
}

/**
 * Click on the journal: take its lock. The user can type straight away (unless someone
 * else is known to be editing); if the lock is refused, what they typed is dropped.
 */
function startEditing() {
    const journal = currentJournal;
    if (sync.holding === journal) {
        journalArea.readOnly = false;
        return Promise.resolve(true);
    }
    if (sync.acquiring) {
        return sync.acquiring;
    }
    const lock = sync.locks[journal];
    journalArea.readOnly = Boolean(lock && !lock.mine);
    const shown = journalArea.value;
    sync.acquiringJournal = journal;

    sync.acquiring = (async () => {
        try {
            const result = await api(`simulations/${simId}/lock`, {
                method: "POST",
                body: { journal, action: "acquire", run: sync.run },
            });
            sync.holding = journal;
            sync.acquiringJournal = null;
            sync.saveState = sync.dirty ? "editing" : "";
            setNotice("");

            // Someone saved after this page last polled: continue from their text
            const latest = result.value ?? JOURNAL_TEMPLATES[journal];
            if (latest !== shown) {
                if (sync.dirty) {
                    setNotice("The journal had just been updated, please retype your last change");
                }
                sync.dirty = false;
                sync.saveState = "";
                sync.journals[journal] = latest;
                if (currentJournal === journal) {
                    journalArea.value = latest;
                }
            }

            if (sync.dirty) {
                sync.journals[journal] = journalArea.value; // typed while the lock was on its way
            }
            if (document.activeElement === journalArea && currentJournal === journal) {
                journalArea.readOnly = false;
                if (sync.dirty) {
                    scheduleSave();
                }
                return true;
            }
            // Left the journal while the lock was on its way
            await saveJournal();
            releaseLock();
            return false;
        } catch (e) {
            sync.acquiringJournal = null;
            sync.dirty = false;
            journalArea.readOnly = true;
            renderJournal();
            if (e.status === 409 && e.data.locked_by) {
                setNotice(`${e.data.locked_by} is editing`);
            } else if (e.status === 409) {
                poll(); // a new run started
            } else {
                setNotice("Could not start editing: " + e.message);
            }
            return false;
        } finally {
            sync.acquiring = null;
            sync.acquiringJournal = null;
        }
    })();
    return sync.acquiring;
}

/** Click outside the journal: save, then free it for others. */
async function finishEditing() {
    journalArea.readOnly = true;
    if (!sync.holding) {
        return; // still taking the lock: startEditing() saves and releases when it arrives
    }
    const journal = sync.holding;
    await saveJournal();
    // Clicked straight back in while saving: keep the lock
    if (sync.holding === journal && document.activeElement !== journalArea) {
        releaseLock();
    } else if (sync.holding === journal) {
        journalArea.readOnly = false;
    }
}

function releaseLock({ keepalive = false } = {}) {
    const journal = sync.holding;
    if (!journal) {
        return;
    }
    stopEditing();
    api(`simulations/${simId}/lock`, {
        method: "POST",
        body: { journal, action: "release" },
        keepalive,
    }).catch(() => { /* expires on its own */ });
}

/** Forget the lock locally (unsaved typing is dropped). */
function stopEditing() {
    sync.holding = null;
    sync.dirty = false;
    sync.saveState = "";
    clearTimeout(sync.saveTimer);
    journalArea.readOnly = true;
}

function onJournalInput() {
    if (!isEditing(currentJournal)) {
        return;
    }
    sync.dirty = true;
    sync.saveState = "editing";
    renderJournalStatus();
    // While the lock is on its way, startEditing() takes over the text once it arrives
    if (sync.holding === currentJournal) {
        sync.journals[currentJournal] = journalArea.value;
        scheduleSave();
    }
}

function scheduleSave() {
    clearTimeout(sync.saveTimer);
    sync.saveTimer = setTimeout(saveJournal, SAVE_DELAY_MS);
}

/** Save the held journal if it has unsaved typing. Saves never overlap. */
async function saveJournal() {
    clearTimeout(sync.saveTimer);
    if (sync.saving) {
        await sync.saving;
    }
    if (!sync.holding || !sync.dirty) {
        return;
    }
    const journal = sync.holding;
    sync.dirty = false;
    sync.saveState = "saving";
    renderJournalStatus();
    sync.saving = api(`simulations/${simId}/state`, {
        method: "POST",
        body: { key: `journal:${journal}`, value: sync.journals[journal], run: sync.run },
    }).then(() => {
        sync.saveState = sync.dirty ? "editing" : "saved";
    }).catch(e => {
        if (e.status === 409 && e.data.locked_by) {
            stopEditing();
            setNotice(`${e.data.locked_by} took over the journal, your last changes were not saved`);
            poll();
        } else if (e.status === 409) {
            stopEditing();
            poll(); // a new run started
        } else {
            // Network trouble: keep the text and try again
            sync.dirty = true;
            sync.saveState = "error";
            sync.saveTimer = setTimeout(saveJournal, SAVE_DELAY_MS);
        }
    }).finally(() => {
        sync.saving = null;
        renderJournalStatus();
    });
    return sync.saving;
}

/** Insert text at the cursor of the journal, taking the lock first if needed. */
async function insertIntoJournal(text) {
    journalArea.focus();
    if (!(await startEditing())) {
        return;
    }
    const { selectionStart: start, selectionEnd: end } = journalArea;
    journalArea.value = journalArea.value.slice(0, start) + text + journalArea.value.slice(end);
    journalArea.setSelectionRange(start + text.length, start + text.length);
    onJournalInput();
}

/** Another journal was picked in the dropdown. */
function showJournal() {
    setNotice("");
    renderJournal();
    renderJournalStatus();
}

// ---- Vital signs and runs (staff) ----------------------------------------------

async function saveVital(id, value) {
    if (value === "") {
        return;
    }
    try {
        await api(`simulations/${simId}/state`, { method: "POST", body: { key: id, value, run: sync.run } });
    } catch (e) {
        setNotice(e.status === 409 ? "A new run has started" : "Saving the value failed: " + e.message);
        poll();
    }
}

async function startNewRun() {
    const ok = confirm("Start a new run?\n\nThe vital signs go back to the case's starting values " +
        "and all journals are cleared, for everyone in this simulation.");
    if (!ok) {
        return;
    }
    stopEditing();
    try {
        await api(`simulations/${simId}/reset`, { method: "POST" });
        await poll();
    } catch (e) {
        setNotice("Starting a new run failed: " + e.message);
    }
}

// ---- Start -------------------------------------------------------------------

function startSync() {
    journalArea.addEventListener("focus", startEditing);
    journalArea.addEventListener("blur", finishEditing);
    journalArea.addEventListener("input", onJournalInput);

    // Leaving the page: save what's typed and free the journal right away, in one request
    window.addEventListener("pagehide", () => {
        if (!sync.holding) {
            return;
        }
        if (sync.dirty) {
            api(`simulations/${simId}/state`, {
                method: "POST",
                body: { key: `journal:${sync.holding}`, value: sync.journals[sync.holding], run: sync.run, release: true },
                keepalive: true,
            }).catch(() => { /* the lock expires on its own */ });
            stopEditing();
        } else {
            releaseLock({ keepalive: true });
        }
    });
    // Catch up straight away when the tab becomes visible again
    document.addEventListener("visibilitychange", () => {
        if (document.visibilityState === "visible") {
            poll();
        }
    });

    return poll();
}
