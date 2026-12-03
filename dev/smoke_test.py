#!/usr/bin/env python3
"""
Smoke test for the Beds2Bytes API (local development only).

Needs the dev server running and dev users enabled in api/config.php:
    php -S 0.0.0.0:3000 -t v2 v2/dev/router.php
    python3 v2/dev/smoke_test.py [base_url]

Acts as a teacher (the default dev user from api/config.php, who must be in api/admins.php)
and two students via the X-Dev-User header. Creates its own
case and simulation and deletes them at the end. The lock expiry check waits ~16 s.
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000/~bistromd/b2b/api").rstrip("/")
TEACHER, S1, S2 = None, "smoke_student1", "smoke_student2"

# 1x1 transparent PNG
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)

failures = 0


def call(method, path, user=TEACHER, body=None, raw=None, content_type=None):
    headers = {"X-Dev-User": user} if user else {}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    elif raw is not None:
        data, headers["Content-Type"] = raw, content_type
    req = urllib.request.Request(BASE + "/" + path.lstrip("/"), data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text


def check(name, cond, info=None):
    global failures
    if cond:
        print(f"  ok   {name}")
    else:
        failures += 1
        print(f"  FAIL {name}" + (f"  -> {info}" if info is not None else ""))


def expect(name, result, status):
    check(name, result[0] == status, result)
    return result[1]


def multipart(field, filename, content, ctype):
    boundary = "----smoketest"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\n"
        f"Content-Type: {ctype}\r\n\r\n"
    ).encode() + content + f"\r\n--{boundary}--\r\n".encode()
    return body, f"multipart/form-data; boundary={boundary}"


print("Users")
me = expect("teacher /users/me", call("GET", "users/me"), 200)
check("teacher is staff", me.get("role") == "staff", me)
if me.get("role") != "staff":
    sys.exit("The default dev user (dev.user in api/config.php) must be listed in api/admins.php")
TEACHER_NAME = me["username"]
me = expect("student /users/me", call("GET", "users/me", S1), 200)
check("student is student", me.get("role") == "student", me)
expect("invalid username -> 401", call("GET", "users/me", "bad user!"), 401)

print("Routing")
expect("unknown path -> 404", call("GET", "nope"), 404)
expect("wrong method -> 405", call("PUT", "cases"), 405)
expect("trailing slash works", call("GET", "cases/"), 200)

print("Cases")
case_body = {
    "case_name": "Smoke test case", "patient_name": "Test", "patient_id": "T-1",
    "base_values": {"hr": 80, "spo2": "97", "bt": 37.0},
    "base_problem": "", "learning_goals": "", "start_point": "", "ai_summary": "",
    "medication_list": "", "lab_samples": "Creatinine 92 µmol/L",
}
expect("student can't create", call("POST", "cases", S1, case_body), 403)
expect("missing field -> 422", call("POST", "cases", body={"case_name": "x"}), 422)
expect("unknown base value -> 422", call("POST", "cases", body={**case_body, "base_values": {"xx": 1}}), 422)
expect("invalid JSON -> 400", call("POST", "cases", raw=b"{nope", content_type="application/json"), 400)
case = expect("create case", call("POST", "cases", body=case_body), 201)
cid = case["id"]
check("spo2 stored as number", case["base_values"].get("spo2") == 97, case["base_values"])
check("unicode kept", case["lab_samples"] == "Creatinine 92 µmol/L")
case = expect("patch case", call("PATCH", f"cases/{cid}", body={"patient_name": "Patched", "base_values": {"hr": 120}}), 200)
check("patch merges base_values", case["base_values"] == {"hr": 120, "spo2": 97, "bt": 37.0}, case["base_values"])
check("patch keeps other fields", case["patient_id"] == "T-1" and case["patient_name"] == "Patched")
cases = expect("list cases (student)", call("GET", "cases", S1), 200)
check("list is a flat array", isinstance(cases, list) and any(c["id"] == cid for c in cases))
expect("missing case -> 404", call("GET", "cases/999999"), 404)

print("Simulations")
expect("student can't create", call("POST", "simulations", S1, {"case_id": cid, "name": "x"}), 403)
expect("unknown case -> 404", call("POST", "simulations", body={"case_id": 999999, "name": "x"}), 404)
sim = expect("create simulation", call("POST", "simulations", body={"case_id": cid, "name": "Smoke sim", "passphrase": "secret"}), 201)
sid = sim["id"]
check("teacher sees passphrase", sim.get("passphrase") == "secret")
sims = expect("list active (student)", call("GET", "simulations", S1), 200)
mine = next((s for s in sims if s["id"] == sid), None)
check("listed, not joined, no passphrase", mine and mine["joined"] is False and "passphrase" not in mine, mine)
expect("student can't open before joining", call("GET", f"simulations/{sid}", S1), 403)
expect("wrong passphrase -> 403", call("POST", f"simulations/{sid}/join", S1, {"passphrase": "nope"}), 403)
expect("join", call("POST", f"simulations/{sid}/join", S1, {"passphrase": "secret"}), 200)
expect("join again is fine", call("POST", f"simulations/{sid}/join", S1, {"passphrase": "secret"}), 200)
expect("second student joins", call("POST", f"simulations/{sid}/join", S2, {"passphrase": "secret"}), 200)
sim = expect("student opens it", call("GET", f"simulations/{sid}", S1), 200)
check("includes case, hides passphrase", sim["case"]["id"] == cid and "passphrase" not in sim, sim)
expect("patch simulation", call("PATCH", f"simulations/{sid}", body={"name": "Smoke sim 2"}), 200)
mine_list = expect("simulations/user", call("GET", "simulations/user"), 200)
check("own list has it", any(s["id"] == sid and s["name"] == "Smoke sim 2" for s in mine_list))
expect("case in use can't be deleted", call("DELETE", f"cases/{cid}"), 409)

print("Sync")
st = expect("first poll", call("GET", f"simulations/{sid}/state", S1), 200)
check("full state, run 1, nothing yet", st["full"] and st["run"] == 1 and st["changes"] == [] and st["version"] == 0, st)
r = expect("teacher sets hr", call("POST", f"simulations/{sid}/state", body={"key": "hr-value", "value": "135", "run": 1}), 200)
check("version 1", r == {"run": 1, "version": 1}, r)
expect("student can't set vitals", call("POST", f"simulations/{sid}/state", S1, {"key": "hr-value", "value": "60"}), 403)
expect("vital must be a number", call("POST", f"simulations/{sid}/state", body={"key": "hr-value", "value": "abc"}), 422)
expect("unknown key -> 422", call("POST", f"simulations/{sid}/state", body={"key": "nope", "value": "1"}), 422)
st = expect("student polls", call("GET", f"simulations/{sid}/state?since=0&run=1", S1), 200)
check("sees hr change", not st["full"] and [(c["key"], c["value"], c["updated_by"]) for c in st["changes"]] == [("hr-value", "135", TEACHER_NAME)], st)

expect("s1 takes nurse journal", call("POST", f"simulations/{sid}/lock", S1, {"journal": "nurse_notes", "action": "acquire"}), 200)
r = expect("s2 can't take it", call("POST", f"simulations/{sid}/lock", S2, {"journal": "nurse_notes", "action": "acquire"}), 409)
check("409 names the editor", r.get("locked_by") == S1, r)
expect("s2 can't save it", call("POST", f"simulations/{sid}/state", S2, {"key": "journal:nurse_notes", "value": "hijack"}), 409)
r = expect("s2 takes phys journal", call("POST", f"simulations/{sid}/lock", S2, {"journal": "phys_notes", "action": "acquire"}), 200)
check("unwritten journal has value null", r.get("value") is None, r)
expect("s1 saves nurse journal", call("POST", f"simulations/{sid}/state", S1, {"key": "journal:nurse_notes", "value": "BP checked 10:05", "run": 1}), 200)
st = expect("s2 polls since 1", call("GET", f"simulations/{sid}/state?since=1&run=1", S2), 200)
check("sees journal, not hr again", [c["key"] for c in st["changes"]] == ["journal:nurse_notes"], st)
check("sees both locks", st["locks"].get("nurse_notes", {}).get("user") == S1 and st["locks"].get("phys_notes", {}).get("mine") is True, st["locks"])
check("lock-only row not in changes", all(c["key"] != "journal:phys_notes" for c in st["changes"]))
expect("s1 releases", call("POST", f"simulations/{sid}/lock", S1, {"journal": "nurse_notes", "action": "release"}), 200)
expect("s2 now takes nurse journal", call("POST", f"simulations/{sid}/lock", S2, {"journal": "nurse_notes", "action": "acquire"}), 200)
expect("s2 saves (last editor wins)", call("POST", f"simulations/{sid}/state", S2, {"key": "journal:nurse_notes", "value": "Taken over"}), 200)
r = expect("s1 takes phys journal after s2 saves+releases",
           (call("POST", f"simulations/{sid}/state", S2, {"key": "journal:phys_notes", "value": "Physio done", "release": True}),
            call("POST", f"simulations/{sid}/lock", S1, {"journal": "phys_notes", "action": "acquire"}))[1], 200)
check("lock answer has the current text", r.get("value") == "Physio done", r)
expect("bad journal -> 422", call("POST", f"simulations/{sid}/lock", S2, {"journal": "x", "action": "acquire"}), 422)

print("New run")
expect("student can't reset", call("POST", f"simulations/{sid}/reset", S1), 403)
r = expect("teacher resets", call("POST", f"simulations/{sid}/reset"), 200)
check("run 2", r.get("run") == 2, r)
st = expect("poll with old run", call("GET", f"simulations/{sid}/state?since=3&run=1", S1), 200)
check("full, empty, no locks", st["full"] and st["run"] == 2 and st["changes"] == [] and st["locks"] == {}, st)
r = expect("save with old run -> 409", call("POST", f"simulations/{sid}/state", body={"key": "hr-value", "value": "90", "run": 1}), 409)
check("409 tells the new run", r.get("run") == 2, r)

print("Lock expiry (waits 16 s)")
expect("s1 takes ergo journal", call("POST", f"simulations/{sid}/lock", S1, {"journal": "ergo_notes", "action": "acquire"}), 200)
time.sleep(8)
call("GET", f"simulations/{sid}/state?since=0&run=2&holding=ergo_notes", S1)  # poll renews
time.sleep(8)
expect("still s1's after renewal (16 s)", call("POST", f"simulations/{sid}/lock", S2, {"journal": "ergo_notes", "action": "acquire"}), 409)
time.sleep(16)
expect("free after s1 stops polling", call("POST", f"simulations/{sid}/lock", S2, {"journal": "ergo_notes", "action": "acquire"}), 200)

print("Images")
png, ctype = multipart("file", "dot.png", PNG, "image/png")
expect("student can't upload", call("POST", f"rooms/{sid}/images", S1, raw=png, content_type=ctype), 403)
txt, ttype = multipart("file", "evil.png", b"<?php echo 1;", "image/png")
expect("non-image -> 400", call("POST", f"rooms/{sid}/images", raw=txt, content_type=ttype), 400)
expect("no file -> 400", call("POST", f"rooms/{sid}/images", raw=b"", content_type="multipart/form-data; boundary=x"), 400)
up = expect("upload png", call("POST", f"rooms/{sid}/images", raw=png, content_type=ctype), 201)
imgs = expect("student lists images", call("GET", f"rooms/{sid}/images", S1), 200)
check("one image, same url", imgs["images"] == [up["url"]], imgs)
origin = BASE.split("/~")[0]
with urllib.request.urlopen(origin + up["url"]) as r:
    check("image is served", r.status == 200 and r.read() == PNG)
expect("delete images", call("DELETE", f"rooms/{sid}/images"), 200)
imgs = expect("list after delete", call("GET", f"rooms/{sid}/images"), 200)
check("no images", imgs["images"] == [])

print("Cleanup")
expect("delete simulation", call("DELETE", f"simulations/{sid}"), 200)
expect("deleted simulation -> 404", call("GET", f"simulations/{sid}"), 404)
expect("delete case", call("DELETE", f"cases/{cid}"), 200)

print(f"\n{'All checks passed' if not failures else f'{failures} check(s) FAILED'}")
sys.exit(1 if failures else 0)
