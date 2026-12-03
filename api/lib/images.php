<?php
// /rooms/{id}/images: images of a simulation (room id = simulation id).
// Stored as api/uploads/<sim id>/<random>.<ext> and served directly by Apache.
declare(strict_types=1);

// Checked on the file contents, not the name. No svg/html: they could run scripts.
const IMAGE_TYPES = [
    'image/png' => 'png',
    'image/jpeg' => 'jpg',
    'image/gif' => 'gif',
    'image/webp' => 'webp',
];

function uploads_dir(int $simId): string
{
    return __DIR__ . '/../uploads/' . $simId;
}

/** URL path of the api/ folder, e.g. /~bistromd/b2b/api */
function api_base_path(): string
{
    return rtrim(str_replace('\\', '/', dirname($_SERVER['SCRIPT_NAME'])), '/');
}

/** Image files of a simulation, oldest first. */
function sim_image_files(int $simId): array
{
    $files = array_filter(
        glob(uploads_dir($simId) . '/*') ?: [],
        fn ($f) => in_array(pathinfo($f, PATHINFO_EXTENSION), IMAGE_TYPES, true),
    );
    usort($files, fn ($a, $b) => filemtime($a) <=> filemtime($b) ?: strcmp($a, $b));
    return $files;
}

function image_url(int $simId, string $file): string
{
    return api_base_path() . '/uploads/' . $simId . '/' . rawurlencode(basename($file));
}

function delete_sim_images(int $simId): bool
{
    $dir = uploads_dir($simId);
    if (!is_dir($dir)) {
        return false;
    }
    foreach (glob($dir . '/*') ?: [] as $file) {
        unlink($file);
    }
    rmdir($dir);
    return true;
}

// GET /rooms/{id}/images
function images_list(int $simId): never
{
    accessible_sim($simId);
    send_json([
        'room_id' => $simId,
        'images' => array_map(fn ($f) => image_url($simId, $f), sim_image_files($simId)),
    ]);
}

// POST /rooms/{id}/images  multipart field "file"
function images_upload(int $simId): never
{
    require_staff();
    find_sim($simId);

    $file = $_FILES['file'] ?? null;
    if ($file === null) {
        // PHP drops the whole body when it is larger than post_max_size
        if ((int) ($_SERVER['CONTENT_LENGTH'] ?? 0) > 0 && empty($_POST)) {
            fail(413, 'The file is too large');
        }
        fail(400, "No file uploaded (multipart field 'file')");
    }
    if (!is_int($file['error'])) {
        fail(400, 'Upload one file at a time');
    }
    match ($file['error']) {
        UPLOAD_ERR_OK => null,
        UPLOAD_ERR_INI_SIZE, UPLOAD_ERR_FORM_SIZE => fail(413, 'The file is too large'),
        UPLOAD_ERR_NO_FILE => fail(400, "No file uploaded (multipart field 'file')"),
        default => fail(500, 'Upload failed on the server (error ' . $file['error'] . ')'),
    };

    $mime = (new finfo(FILEINFO_MIME_TYPE))->file($file['tmp_name']);
    $ext = IMAGE_TYPES[$mime] ?? null;
    if ($ext === null) {
        fail(400, 'Only png, jpg, gif and webp images are allowed');
    }

    $dir = uploads_dir($simId);
    if (!is_dir($dir) && !mkdir($dir, 0755, true) && !is_dir($dir)) {
        fail(500, 'Could not create the upload folder');
    }
    $name = bin2hex(random_bytes(16)) . '.' . $ext;
    if (!move_uploaded_file($file['tmp_name'], "$dir/$name")) {
        fail(500, 'Could not save the file');
    }
    chmod("$dir/$name", 0644);
    send_json(['url' => image_url($simId, $name)], 201);
}

// DELETE /rooms/{id}/images: all images of the simulation
function images_delete(int $simId): never
{
    require_staff();
    find_sim($simId);
    send_json(['room_id' => $simId, 'deleted' => delete_sim_images($simId)]);
}
