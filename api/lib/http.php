<?php
// JSON responses, errors and request body helpers.
declare(strict_types=1);

/** Thrown anywhere to answer with {"detail": "..."} and the given status. */
final class HttpError extends Exception
{
    public function __construct(
        public readonly int $status,
        string $detail,
        public readonly array $extra = [],
    ) {
        parent::__construct($detail);
    }
}

function fail(int $status, string $detail, array $extra = []): never
{
    throw new HttpError($status, $detail, $extra);
}

function send_json(mixed $data, int $status = 200): never
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR);
    exit;
}

/** The request body as a JSON object (associative array). An empty body gives []. */
function json_body(): array
{
    static $body = null;
    if ($body !== null) {
        return $body;
    }
    $raw = file_get_contents('php://input');
    if ($raw === '' || $raw === false) {
        return $body = [];
    }
    try {
        $data = json_decode($raw, true, 32, JSON_THROW_ON_ERROR);
    } catch (JsonException) {
        fail(400, 'Request body is not valid JSON');
    }
    if (!is_array($data) || (array_is_list($data) && $data !== [])) {
        fail(400, 'Request body must be a JSON object');
    }
    return $body = $data;
}

function text_length(string $s): int
{
    return function_exists('mb_strlen') ? mb_strlen($s, 'UTF-8') : (int) preg_match_all('/./us', $s);
}

/**
 * A text field from the body. Returns null when it is absent and not required.
 * Numbers are accepted and turned into text.
 */
function body_text(array $body, string $key, int $maxChars, bool $required = false, bool $allowEmpty = true): ?string
{
    if (!array_key_exists($key, $body) || $body[$key] === null) {
        if ($required) {
            fail(422, "Field '$key' is required");
        }
        return null;
    }
    $v = $body[$key];
    if (is_int($v) || is_float($v)) {
        $v = (string) $v;
    }
    if (!is_string($v) || !preg_match('//u', $v)) {
        fail(422, "Field '$key' must be text");
    }
    if (!$allowEmpty && trim($v) === '') {
        fail(422, "Field '$key' can't be empty");
    }
    if (text_length($v) > $maxChars) {
        fail(422, "Field '$key' is too long (max $maxChars characters)");
    }
    return $v;
}

/** A positive integer id from the body (number or digit string). */
function body_id(array $body, string $key, bool $required = false): ?int
{
    if (!array_key_exists($key, $body) || $body[$key] === null) {
        if ($required) {
            fail(422, "Field '$key' is required");
        }
        return null;
    }
    $v = $body[$key];
    if (is_string($v) && ctype_digit($v)) {
        $v = (int) $v;
    }
    if (!is_int($v) || $v < 1) {
        fail(422, "Field '$key' must be a positive whole number");
    }
    return $v;
}

function body_bool(array $body, string $key): ?bool
{
    if (!array_key_exists($key, $body) || $body[$key] === null) {
        return null;
    }
    if (!is_bool($body[$key])) {
        fail(422, "Field '$key' must be true or false");
    }
    return $body[$key];
}

/** A non-negative integer from the query string, or $default. */
function query_int(string $key, ?int $default = null): ?int
{
    $v = $_GET[$key] ?? null;
    if ($v === null || $v === '') {
        return $default;
    }
    if (!is_string($v) || !ctype_digit($v) || strlen($v) > 18) {
        fail(422, "Query parameter '$key' must be a whole number");
    }
    return (int) $v;
}

/** MariaDB DATETIME (stored in UTC) as ISO 8601. */
function iso_time(?string $dt): ?string
{
    return $dt === null ? null : str_replace(' ', 'T', $dt) . 'Z';
}
