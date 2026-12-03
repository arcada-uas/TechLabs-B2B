// Shared by every page: where the API is, API calls and small helpers.
// There is no login in the app: the whole site sits behind SSO, and the API knows
// the user from the SSO session cookie the browser sends along.
"use strict";

// This file lives in the app's root folder, so the app and API addresses follow from
// its own URL, e.g. https://cgi.arcada.fi/~bistromd/b2b/ and .../b2b/api/
const APP_URL = new URL("./", document.currentScript.src);
const API_URL = new URL("api/", APP_URL);

class ApiError extends Error {
    constructor(status, detail, data = {}) {
        super(detail);
        this.status = status;   // 0 = no connection
        this.data = data;       // the whole error body, e.g. {detail, locked_by}
    }
}

/**
 * Call the API. path is relative to api/, e.g. "cases/1".
 * body is sent as JSON, form (FormData) as multipart. Returns the parsed JSON.
 * Throws ApiError with the server's "detail" message when the call fails.
 */
async function api(path, { method = "GET", body, form, keepalive = false } = {}) {
    const options = {
        method,
        keepalive,
        credentials: "same-origin",
        // An expired SSO session answers with a redirect to the login page; don't follow it
        redirect: "manual",
        headers: { "Accept": "application/json" },
    };
    if (form) {
        options.body = form;
    } else if (body !== undefined) {
        options.body = JSON.stringify(body);
        options.headers["Content-Type"] = "application/json";
    }

    let response;
    try {
        response = await fetch(new URL(path, API_URL), options);
    } catch {
        throw new ApiError(0, "No connection to the server");
    }

    const isJson = (response.headers.get("Content-Type") || "").includes("application/json");
    if (response.type === "opaqueredirect" || !isJson) {
        sessionExpired();
        throw new ApiError(response.status, "The session has expired");
    }
    const data = await response.json();
    if (!response.ok) {
        throw new ApiError(response.status, data.detail || "Something went wrong", data);
    }
    return data;
}

/** The SSO session ran out: reload the page, which goes through the SSO login again. */
function sessionExpired() {
    // Don't loop if the server keeps answering with something that isn't JSON
    const last = Number(sessionStorage.getItem("b2b-reloaded-at") || 0);
    if (Date.now() - last > 15000) {
        sessionStorage.setItem("b2b-reloaded-at", String(Date.now()));
        location.reload();
    }
}

/** The logged-in user: {id, username, role, is_staff}. Fetched once per page. */
let mePromise = null;
function getMe() {
    mePromise ??= api("users/me");
    return mePromise;
}

/** Make text safe to put inside innerHTML. */
function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, c => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[c]);
}
