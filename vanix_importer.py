#!/usr/bin/env python3
"""Prepare and optionally install a complete AN1x/VANIX library.

The tool is deliberately conservative: source files are never moved or deleted.
It extracts ZIP archives into a staging directory, copies existing
.vanixpreset files into VANIX's user preset directory, and writes a manifest
for formats that still require VANIX's own importer or manual conversion.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
import struct
import zlib
from datetime import datetime, timezone
from pathlib import Path


from platform_paths import default_library
DEFAULT_SOURCE = Path.cwd()
DEFAULT_VANIX = default_library()

PRESET_EXTENSIONS = {".vanixpreset"}
VANIX_IMPORT_EXTENSIONS = {".an1", ".syx"}
CONVERSION_CANDIDATES = {".an2", ".ans", ".anp", ".b01", ".b02", ".lib", ".ins"}
SEQUENCE_EXTENSIONS = {".mid", ".lso", ".mix"}
ARCHIVE_EXTENSIONS = {".zip", ".rar"}
METADATA_EXTENSIONS = {".txt", ".htm", ".html", ".rtf", ".pdf", ".xls", ".plist"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_extract_zip(path: Path, destination: Path) -> list[str]:
    extracted: list[str] = []
    with zipfile.ZipFile(path) as archive:
        root = destination.resolve()
        for member in archive.infolist():
            target = (destination / member.filename).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"Unsafe ZIP member: {member.filename}")
        archive.extractall(destination)
        extracted = [member.filename for member in archive.infolist() if not member.is_dir()]
    return extracted


def classify(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in PRESET_EXTENSIONS:
        return "vanixpreset-copy"
    if suffix in VANIX_IMPORT_EXTENSIONS:
        return "vanix-import"
    if suffix in CONVERSION_CANDIDATES:
        return "conversion-candidate"
    if suffix in SEQUENCE_EXTENSIONS:
        return "midi-sequence"
    if suffix in ARCHIVE_EXTENSIONS:
        return "archive"
    if suffix in METADATA_EXTENSIONS:
        return "metadata"
    return "unknown"


TAG_RULES = {
    "bass": "bass", "lead": "lead", "pad": "pad", "string": "strings",
    "brass": "brass", "key": "keys", "piano": "piano", "organ": "organ",
    "arp": "arps", "seq": "sequence", "sequence": "sequence",
    "drum": "drums", "perc": "percussion", "fx": "synth-fx",
    "effect": "synth-fx", "ambient": "ambient", "bell": "bells",
    "pluck": "plucks", "guitar": "guitar", "vocal": "vocal",
    "choir": "vocal", "poly": "poly", "chrom": "chromatic",
}


def inferred_tags(path: Path, preset: dict[str, object] | None = None) -> list[str]:
    metadata = (preset or {}).get("metadata", {})
    origin = (preset or {}).get("origin", {})
    collection = (preset or {}).get("collection", {})
    values = [str(path), str(metadata.get("name", "")), str(origin.get("sourceFile", "")), str(collection.get("name", ""))]
    text = " ".join(values).lower()
    words = set(re.findall(r"[a-z0-9]+", text))
    tags = {f"format:{path.suffix.lower().lstrip('.') }"}
    for word, tag in TAG_RULES.items():
        if word in words or any(word in value for value in words):
            tags.add(tag)
    if collection.get("name"):
        tags.add("bank:" + re.sub(r"[^a-z0-9]+", "-", str(collection["name"]).lower()).strip("-"))
    if origin.get("sourceFile"):
        tags.add("source:" + Path(str(origin["sourceFile"])).stem.lower())
    return sorted(tags)


def tag_preset_file(path: Path) -> bool:
    try:
        document = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    metadata = document.get("metadata")
    if not isinstance(metadata, dict):
        return False
    old_tags = metadata.get("tags", [])
    if not isinstance(old_tags, list):
        old_tags = []
    tags = sorted({str(tag) for tag in old_tags} | set(inferred_tags(path, document)))
    if tags == old_tags:
        return False
    metadata["tags"] = tags
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n",encoding='utf-8')
    return True


def recover_zip(path: Path, destination: Path, failures=None) -> list[str]:
    """Recover local ZIP entries with verified CRC when the central index is absent."""
    data=path.read_bytes();pos=0;names=[];total=0
    while True:
        pos=data.find(b'PK\x03\x04',pos)
        if pos<0:break
        if pos+30>len(data):break
        _,version,flags,method,mtime,mdate,crc,size,rawsize,nlen,xlen=struct.unpack_from('<IHHHHHIIIHH',data,pos)
        if flags&1:raise ValueError('encrypted ZIP cannot be recovered')
        start=pos+30+nlen+xlen
        name=data[pos+30:pos+30+nlen].decode('utf-8' if flags&2048 else 'cp437')
        target=(destination/name.replace('\\','/')).resolve();root=destination.resolve()
        if target!=root and root not in target.parents:raise ValueError('unsafe recovered ZIP member')
        if method==8:
            decoder=zlib.decompressobj(-15)
            try:raw=decoder.decompress(data[start:],64*1024*1024+1)
            except zlib.error as error:
                if failures is not None:failures.append({'member':name,'reason':str(error)})
                pos=start;continue
            if not decoder.eof or len(raw)>64*1024*1024:
                if failures is not None:failures.append({'member':name,'reason':'truncated or oversized entry'})
                pos=start;continue
            consumed=len(data[start:])-len(decoder.unused_data)
        elif method==0 and not flags&8:
            consumed=size;raw=data[start:start+size]
        else:raise ValueError('unsupported ZIP recovery compression')
        end=start+consumed
        if flags&8:
            if data[end:end+4]==b'PK\x07\x08':end+=4
            if end+12>len(data):break
            crc,size,rawsize=struct.unpack_from('<III',data,end);end+=12
        if len(raw)!=rawsize or consumed!=size or zlib.crc32(raw)!=crc:
            if failures is not None:failures.append({'member':name,'reason':'CRC/size check failed'})
            pos=start;continue
        total+=len(raw)
        if total>512*1024*1024:raise ValueError('ZIP recovery size limit exceeded')
        if not name.endswith('/'):
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);names.append(name)
        pos=end
    if not names:raise ValueError('no verified local ZIP entries recovered')
    return names

def collect(source: Path, staging: Path, archive_events=None) -> list[Path]:
    staging.mkdir(parents=True, exist_ok=True)
    seen: set[Path] = set()
    pending = [source] if source.is_file() else list(source.rglob("*"))
    all_files: list[Path] = []
    while pending:
        path = pending.pop(0)
        if not path.is_file() or path in seen:
            continue
        seen.add(path)
        all_files.append(path)
        if path.suffix.lower() == ".zip":
            target = staging / path.stem
            target.mkdir(parents=True, exist_ok=True)
            try:safe_extract_zip(path, target)
            except zipfile.BadZipFile:
                try:
                    failures=[];recovered=recover_zip(path,target,failures)
                    if archive_events is not None:archive_events.append({'source':str(path),'status':'partially-recovered-archive','verified_entries':len(recovered),'rejected_entries':failures})
                except (ValueError,zlib.error) as error:
                    if archive_events is not None:archive_events.append({'source':str(path),'status':'damaged-archive','reason':str(error)})
            pending.extend(target.rglob("*"))
    return all_files


def backup_library(vanix: Path, output: Path) -> Path | None:
    files = [vanix / "preset-files.json", vanix / "preset-banks.json", vanix / "library-preferences.json"]
    existing = [path for path in files if path.exists()]
    if not existing:
        return None
    backup = output / "vanix-library-backup"
    backup.mkdir(parents=True, exist_ok=True)
    for path in existing:
        shutil.copy2(path, backup / path.name)
    return backup


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--vanix-library", type=Path, default=DEFAULT_VANIX)
    parser.add_argument("--output", type=Path, default=Path.cwd() / "vanix-import-20261205")
    parser.add_argument("--install-vanixpresets", action="store_true", help="Copy .vanixpreset files into VANIX User Library/Presets")
    parser.add_argument("--tag-existing", action="store_true", help="Add deterministic tags to existing VANIX .vanixpreset files")
    args = parser.parse_args()

    source = args.source.expanduser().resolve()
    output = args.output.expanduser().resolve()
    staging = output / "staging"
    output.mkdir(parents=True, exist_ok=True)
    if not source.is_dir():
        print(f"Source directory not found: {source}", file=sys.stderr)
        return 2

    records: list[dict[str, object]] = []
    files = collect(source, staging)
    for path in files:
        kind = classify(path)
        record: dict[str, object] = {
            "path": str(path),
            "relative_to_source": str(path.relative_to(source)) if source in path.parents else None,
            "extension": path.suffix.lower(),
            "kind": kind,
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
            "action": "report-only",
        }
        if kind == "vanixpreset-copy" and args.install_vanixpresets:
            destination = args.vanix_library / "Presets" / path.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists() and sha256(destination) != record["sha256"]:
                destination = destination.with_name(f"{destination.stem} (imported){destination.suffix}")
            if not destination.exists():
                shutil.copy2(path, destination)
            record["destination"] = str(destination)
            record["action"] = "copied"
        elif kind == "vanix-import":
            record["action"] = "ready-for-VANIX-import"
        elif kind == "conversion-candidate":
            record["action"] = "requires-format-conversion"
        elif kind == "archive":
            record["action"] = "extracted-or-inspected"
        records.append(record)

    tagged = 0
    tag_backup = None
    if args.tag_existing:
        preset_dir = args.vanix_library / "Presets"
        existing = list(preset_dir.glob("*.vanixpreset")) if preset_dir.is_dir() else []
        tag_backup = output / "vanix-preset-backup"
        tag_backup.mkdir(parents=True, exist_ok=True)
        for path in existing:
            shutil.copy2(path, tag_backup / path.name)
            tagged += int(tag_preset_file(path))

    backup = backup_library(args.vanix_library, output) if args.install_vanixpresets or args.tag_existing else None
    manifest = {
        "tool": "vanix-importer",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": str(source),
        "vanix_library": str(args.vanix_library),
        "output": str(output),
        "backup": str(backup) if backup else None,
        "tag_backup": str(tag_backup) if tag_backup else None,
        "tagged_existing_presets": tagged,
        "records": records,
    }
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",encoding='utf-8')
    counts: dict[str, int] = {}
    for record in records:
        kind = str(record["kind"])
        counts[kind] = counts.get(kind, 0) + 1
    print(json.dumps({"output": str(output), "manifest": str(manifest_path), "counts": counts}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
