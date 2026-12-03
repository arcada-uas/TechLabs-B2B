<?php
// /cases: patient cases. Everyone can read them, staff can change them.
declare(strict_types=1);

// Text fields => max length in characters (VARCHAR columns 255/64, TEXT columns: 65535 bytes = 16000 chars at 4 bytes each)
const CASE_TEXT_FIELDS = [
    'case_name' => 255,
    'patient_name' => 255,
    'patient_id' => 64,
    'base_problem' => 16000,
    'learning_goals' => 16000,
    'start_point' => 16000,
    'ai_summary' => 16000,
    'medication_list' => 16000,
    'lab_samples' => 16000,
];

// Starting vital signs the dashboard reads
const BASE_VALUE_KEYS = ['hr', 'spo2', 'nibp_high', 'nibp_low', 'gluc', 'bt'];

function case_out(array $row): array
{
    return [
        'id' => (int) $row['id'],
        'user_id' => (int) $row['user_id'],
        'case_name' => $row['case_name'],
        'patient_name' => $row['patient_name'],
        'patient_id' => $row['patient_id'],
        // Decoded as an object so an empty value stays {} in the JSON
        'base_values' => json_decode($row['base_values'], false) ?? new stdClass(),
        'base_problem' => $row['base_problem'],
        'learning_goals' => $row['learning_goals'],
        'start_point' => $row['start_point'],
        'ai_summary' => $row['ai_summary'],
        'medication_list' => $row['medication_list'],
        'lab_samples' => $row['lab_samples'],
        'created_at' => iso_time($row['created_at']),
        'updated_at' => iso_time($row['updated_at']),
    ];
}

function find_case(int $id): array
{
    $row = q('SELECT * FROM cases WHERE id = ?', [$id])->fetch();
    if (!$row) {
        fail(404, 'Case not found');
    }
    return $row;
}

/** Validate base_values: known keys only, numbers (or numeric text); null removes a value. */
function parse_base_values(mixed $values): array
{
    if (!is_array($values) || (array_is_list($values) && $values !== [])) {
        fail(422, "Field 'base_values' must be an object");
    }
    $out = [];
    foreach ($values as $key => $v) {
        if (!in_array($key, BASE_VALUE_KEYS, true)) {
            fail(422, "Unknown base value '$key' (allowed: " . implode(', ', BASE_VALUE_KEYS) . ')');
        }
        if (is_string($v) && trim($v) === '') {
            $v = null;
        }
        if ($v !== null && !is_int($v) && !is_float($v) && !(is_string($v) && is_numeric($v))) {
            fail(422, "Base value '$key' must be a number");
        }
        $out[$key] = $v === null ? null : $v + 0;
    }
    return $out;
}

function encode_base_values(array $values): string
{
    $values = array_filter($values, fn ($v) => $v !== null);
    return json_encode((object) $values, JSON_PRESERVE_ZERO_FRACTION | JSON_THROW_ON_ERROR);
}

// GET /cases
function cases_list(): never
{
    current_user();
    $rows = q('SELECT * FROM cases ORDER BY id')->fetchAll();
    send_json(array_map('case_out', $rows));
}

// GET /cases/{id}
function cases_get(int $id): never
{
    current_user();
    send_json(case_out(find_case($id)));
}

// POST /cases
function cases_create(): never
{
    $user = require_staff();
    $body = json_body();

    $values = [];
    foreach (CASE_TEXT_FIELDS as $field => $max) {
        $values[$field] = body_text($body, $field, $max, required: true, allowEmpty: $field !== 'case_name');
    }
    $base = parse_base_values($body['base_values'] ?? []);

    q(
        'INSERT INTO cases (user_id, base_values, ' . implode(', ', array_keys($values)) . ')
         VALUES (?, ?' . str_repeat(', ?', count($values)) . ')',
        [$user['id'], encode_base_values($base), ...array_values($values)],
    );
    send_json(case_out(find_case((int) db()->lastInsertId())), 201);
}

// PATCH /cases/{id}: only the fields sent; base_values is merged into the stored values
function cases_update(int $id): never
{
    require_staff();
    $row = find_case($id);
    $body = json_body();

    $sets = [];
    $params = [];
    foreach (CASE_TEXT_FIELDS as $field => $max) {
        $v = body_text($body, $field, $max, allowEmpty: $field !== 'case_name');
        if ($v !== null) {
            $sets[] = "$field = ?";
            $params[] = $v;
        }
    }
    if (array_key_exists('base_values', $body) && $body['base_values'] !== null) {
        $merged = array_merge(
            json_decode($row['base_values'], true) ?? [],
            parse_base_values($body['base_values']),
        );
        $sets[] = 'base_values = ?';
        $params[] = encode_base_values($merged);
    }

    if ($sets) {
        q('UPDATE cases SET ' . implode(', ', $sets) . ' WHERE id = ?', [...$params, $id]);
    }
    send_json(case_out(find_case($id)));
}

// DELETE /cases/{id}
function cases_delete(int $id): never
{
    require_staff();
    $row = find_case($id);
    $inUse = (int) q('SELECT COUNT(*) FROM simulations WHERE case_id = ?', [$id])->fetchColumn();
    if ($inUse) {
        fail(409, "Case is used by $inUse simulation(s), delete those first");
    }
    q('DELETE FROM cases WHERE id = ?', [$id]);
    send_json(['message' => "Case \"{$row['case_name']}\" deleted"]);
}
