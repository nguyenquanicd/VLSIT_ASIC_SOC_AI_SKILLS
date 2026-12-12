#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_product_logo.py
# Function : Crop transparent Red, Green, Blue, and Alpha (RGBA) Portable Network Graphics images safely.
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Finalize transparent product-logo Portable Network Graphics (PNG) files.

Actions:
  check   report whether Python 3.8 or later and zlib are available (read-only)
  run     crop an 8-bit, non-interlaced RGBA PNG and save it under a safe name

Exit codes: 0 success, 1 input or file error, 3 prerequisite missing.

Standard library only. The run action requires fully transparent pixels and
preserves the source image by writing a separate output file.

Examples:
  vlsit_product_logo.py check
  vlsit_product_logo.py run generated.png --name Q3AFORMAL
  vlsit_product_logo.py run generated.png --name "Q3\\AFORMAL" --force
"""
import argparse
import pathlib
import struct
import sys
import zlib


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
DEFAULT_OUTPUT_DIR = pathlib.Path("assets") / "logo"


class LogoError(Exception):
    """A user-correctable logo finalization error."""


def _paeth(left, above, upper_left):
    estimate = left + above - upper_left
    left_distance = abs(estimate - left)
    above_distance = abs(estimate - above)
    upper_left_distance = abs(estimate - upper_left)
    if left_distance <= above_distance and left_distance <= upper_left_distance:
        return left
    if above_distance <= upper_left_distance:
        return above
    return upper_left


def _read_rgba_png(path):
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise LogoError("input is not a PNG file")

    position = len(PNG_SIGNATURE)
    width = height = bit_depth = color_type = interlace = None
    compressed = bytearray()
    saw_iend = False
    while position + 12 <= len(data):
        length = struct.unpack_from(">I", data, position)[0]
        chunk_type = data[position + 4:position + 8]
        start = position + 8
        end = start + length
        crc_end = end + 4
        if crc_end > len(data):
            raise LogoError("PNG contains a truncated chunk")
        payload = data[start:end]
        expected_crc = struct.unpack_from(">I", data, end)[0]
        actual_crc = zlib.crc32(chunk_type + payload) & 0xffffffff
        if expected_crc != actual_crc:
            raise LogoError("PNG chunk checksum is invalid")

        if chunk_type == b"IHDR":
            if length != 13:
                raise LogoError("PNG header is invalid")
            width, height, bit_depth, color_type, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            if width < 1 or height < 1:
                raise LogoError("PNG dimensions must be positive")
            if compression != 0 or filtering != 0:
                raise LogoError("PNG uses unsupported compression or filtering")
        elif chunk_type == b"IDAT":
            compressed.extend(payload)
        elif chunk_type == b"IEND":
            saw_iend = True
            break
        position = crc_end

    if not saw_iend or width is None:
        raise LogoError("PNG is missing a complete header or end chunk")
    if bit_depth != 8 or color_type != 6 or interlace != 0:
        raise LogoError("PNG must be 8-bit, non-interlaced RGBA")

    try:
        raw = zlib.decompress(bytes(compressed))
    except zlib.error as exc:
        raise LogoError("PNG image data could not be decompressed: %s" % exc)

    stride = width * 4
    expected_size = height * (stride + 1)
    if len(raw) != expected_size:
        raise LogoError("PNG image data size does not match its dimensions")

    rows = []
    previous = bytearray(stride)
    offset = 0
    for _row_index in range(height):
        filter_type = raw[offset]
        offset += 1
        encoded = raw[offset:offset + stride]
        offset += stride
        row = bytearray(encoded)
        if filter_type > 4:
            raise LogoError("PNG uses an unsupported row filter")
        for index in range(stride):
            left = row[index - 4] if index >= 4 else 0
            above = previous[index]
            upper_left = previous[index - 4] if index >= 4 else 0
            if filter_type == 1:
                predictor = left
            elif filter_type == 2:
                predictor = above
            elif filter_type == 3:
                predictor = (left + above) // 2
            elif filter_type == 4:
                predictor = _paeth(left, above, upper_left)
            else:
                predictor = 0
            row[index] = (row[index] + predictor) & 0xff
        rows.append(row)
        previous = row
    return width, height, rows


def _encode_chunk(chunk_type, payload):
    checksum = zlib.crc32(chunk_type + payload) & 0xffffffff
    return struct.pack(">I", len(payload)) + chunk_type + payload + struct.pack(">I", checksum)


def _encode_rgba_png(width, height, rows):
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    image_data = b"".join(b"\x00" + bytes(row) for row in rows)
    return (PNG_SIGNATURE + _encode_chunk(b"IHDR", header)
            + _encode_chunk(b"IDAT", zlib.compress(image_data, 9))
            + _encode_chunk(b"IEND", b""))


def _slug_part(value):
    output = []
    pending_dash = False
    for character in value.strip().lower():
        if character.isalnum():
            if pending_dash and output:
                output.append("-")
            output.append(character)
            pending_dash = False
        else:
            pending_dash = True
    return "".join(output).strip("-")


def _output_name(raw_name):
    name = raw_name.strip()
    if not name:
        raise LogoError("--name must not be empty")
    if "\\" in name:
        pieces = name.split("\\")
        if len(pieces) != 2 or not pieces[0].strip() or not pieces[1].strip():
            raise LogoError("name must be Product or Branch\\Product with one separator")
        branch_slug = _slug_part(pieces[0])
        product_slug = _slug_part(pieces[1])
        if not branch_slug or not product_slug:
            raise LogoError("branch and product must contain letters or numbers")
        return branch_slug + "-" + product_slug + ".png"
    slug = _slug_part(name)
    if not slug:
        raise LogoError("--name must contain letters or numbers")
    return slug + ".png"


def _crop_rows(width, height, rows):
    min_x = width
    min_y = height
    max_x = -1
    max_y = -1
    has_fully_transparent_pixel = False
    for y, row in enumerate(rows):
        for x in range(width):
            alpha = row[x * 4 + 3]
            if alpha == 0:
                has_fully_transparent_pixel = True
            else:
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)
    if max_x < 0:
        raise LogoError("PNG contains no visible artwork")
    if not has_fully_transparent_pixel:
        raise LogoError("PNG has no fully transparent pixels; regenerate with a transparent background")

    cropped_width = max_x - min_x + 1
    cropped_height = max_y - min_y + 1
    cropped_rows = [row[min_x * 4:(max_x + 1) * 4] for row in rows[min_y:max_y + 1]]
    return cropped_width, cropped_height, cropped_rows


def action_check(_args):
    if sys.version_info < (3, 8):
        print("NOT READY")
        print("missing: Python 3.8 or later")
        return 3
    try:
        zlib.crc32(b"check")
    except Exception as exc:  # pragma: no cover - standard-library prerequisite guard
        print("NOT READY")
        print("missing: zlib support (%s)" % exc)
        return 3
    print("READY: Python %s.%s and standard-library PNG support" % (sys.version_info[0], sys.version_info[1]))
    return 0


def action_run(args):
    source = pathlib.Path(args.input)
    if not source.is_file():
        raise LogoError("input file not found: %s" % source)
    width, height, rows = _read_rgba_png(source)
    cropped_width, cropped_height, cropped_rows = _crop_rows(width, height, rows)
    output_dir = pathlib.Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / _output_name(args.name)
    if source.resolve() == destination.resolve():
        raise LogoError("output path must differ from the source image")
    if destination.exists() and not args.force:
        raise LogoError("%s already exists; choose a new name or pass --force after approval" % destination)

    image_bytes = _encode_rgba_png(cropped_width, cropped_height, cropped_rows)
    if args.force:
        destination.write_bytes(image_bytes)
    else:
        with destination.open("xb") as output_file:
            output_file.write(image_bytes)
    print("OK: wrote %s (%d x %d)" % (destination, cropped_width, cropped_height))
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Finalize a transparent product-logo PNG.")
    subparsers = parser.add_subparsers(dest="action", required=True)
    subparsers.add_parser("check", help="check Python and standard-library PNG support")
    run_parser = subparsers.add_parser("run", help="crop and safely save a transparent RGBA PNG")
    run_parser.add_argument("input", help="generated or edited transparent RGBA PNG")
    run_parser.add_argument("--name", required=True, help="product name or Branch\\Product")
    run_parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="output folder (default: assets/logo)")
    run_parser.add_argument("--force", action="store_true", help="overwrite an existing output after user approval")
    args = parser.parse_args()
    try:
        if args.action == "check":
            return action_check(args)
        return action_run(args)
    except (LogoError, OSError, struct.error, zlib.error) as exc:
        print("ERROR: %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
