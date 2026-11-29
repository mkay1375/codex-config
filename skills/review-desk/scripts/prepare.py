#!/usr/bin/env python3
"""Validate and merge Codex-prepared items without touching review history."""
import argparse
import copy
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from urllib.parse import quote


NEW_REVISION = 'new'


def revision(raw):
    return hashlib.sha256(raw).hexdigest() if raw is not None else NEW_REVISION


def validator():
    spec = importlib.util.spec_from_file_location('review_desk_input', Path(__file__).with_name('server.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def merge_document(current, incoming, reserved_ids=()):
    """Upsert by stable identity, retaining every item absent from this import."""
    if not isinstance(incoming, dict) or incoming.get('version') != 1 or not isinstance(incoming.get('collections'), list):
        raise ValueError('Prepared input needs version 1 and a collections list.')
    # Reserve explicit identities from the entire import before assigning any IDs.
    # This is an allocation pool, not historical ownership: valid new explicit IDs
    # must remain available to their supplied items regardless of input order.
    incoming_ids = set()
    for collection in incoming['collections']:
        if not isinstance(collection, dict) or not isinstance(collection.get('id'), str) or not isinstance(collection.get('items'), list):
            raise ValueError('Each prepared collection needs an id and items list.')
        for item in collection['items']:
            if not isinstance(item, dict):
                raise ValueError('Each prepared item must be an object.')
            if 'id' not in item:
                continue
            ident = item['id']
            if not isinstance(ident, str):
                raise ValueError('Item IDs must be text.')
            if not re.fullmatch(r'[A-Z][A-Z0-9-]*-\d+', ident):
                raise ValueError('Codex-prepared items need stable internal IDs such as ITEM-0001.')
            if ident in incoming_ids:
                raise ValueError(f'Duplicate prepared item: {ident}')
            incoming_ids.add(ident)
    result = copy.deepcopy(current if current is not None else {'version': 1, 'collections': []})
    by_collection = {collection['id']: collection for collection in result['collections']}
    seen_collections = set()
    used_ids = {item['id'] for collection in result['collections'] for item in collection['items']} | set(reserved_ids) | incoming_ids
    owners = {item['id']: collection['id'] for collection in result['collections'] for item in collection['items']}
    watermark = result.get('next_item_number', 1)
    if type(watermark) is not int or watermark < 1:
        raise ValueError('next_item_number must be a positive integer.')
    next_number = max(watermark, max([int(ident[5:]) for ident in used_ids if re.fullmatch(r'ITEM-\d+', ident)] or [0]) + 1)
    for collection in incoming['collections']:
        if not isinstance(collection, dict) or not isinstance(collection.get('id'), str) or not isinstance(collection.get('items'), list):
            raise ValueError('Each prepared collection needs an id and items list.')
        collection_id = collection['id']
        if collection_id in seen_collections:
            raise ValueError(f'Duplicate prepared collection: {collection_id}')
        seen_collections.add(collection_id)
        existing = by_collection.get(collection_id)
        merged = copy.deepcopy(existing or {})
        merged.update({key: value for key, value in collection.items() if key != 'items'})
        records = copy.deepcopy(existing['items'] if existing else [])
        by_id = {item['id']: item for item in records}
        by_source = {}
        for item in records:
            key = item.get('source_key')
            if key:
                if key in by_source:
                    raise ValueError(f'Ambiguous existing source_key in {collection_id}: {key}')
                by_source[key] = item
        seen_ids, seen_sources = set(), set()
        for raw_item in collection['items']:
            if not isinstance(raw_item, dict):
                raise ValueError('Each prepared item must be an object.')
            item = copy.deepcopy(raw_item)
            key, ident = item.get('source_key'), item.get('id')
            if 'source_key' in item and (not isinstance(key, str) or not key.strip() or len(key) > 2000):
                raise ValueError('source_key must be a nonempty stable text key, at most 2,000 characters.')
            if key and key in seen_sources:
                raise ValueError(f'Duplicate prepared source_key in {collection_id}: {key}')
            if key:
                seen_sources.add(key)
            matching_source = by_source.get(key) if key else None
            if matching_source and ident and ident != matching_source['id']:
                raise ValueError(f'Item ID conflicts with existing source_key: {key}')
            if not ident and matching_source:
                ident = matching_source['id']
            if not ident:
                if not key:
                    raise ValueError('Codex must supply a stable source_key for a new item, or reuse its existing id.')
                while f'ITEM-{next_number:06d}' in used_ids:
                    next_number += 1
                ident = f'ITEM-{next_number:06d}'
                next_number += 1
            if not isinstance(ident, str):
                raise ValueError('Item IDs must be text.')
            if ident in reserved_ids and ident not in owners:
                raise ValueError(f'Item {ident} belongs to saved review history; do not assign it to a new source.')
            existing_item = by_id.get(ident)
            if existing_item and key and existing_item.get('source_key') and existing_item['source_key'] != key:
                raise ValueError(f'Item {ident} belongs to a different source_key; do not transfer its review history.')
            if ident in seen_ids:
                raise ValueError(f'Duplicate prepared item: {ident}')
            seen_ids.add(ident)
            if ident in owners and owners[ident] != collection_id:
                raise ValueError(f'Item {ident} already belongs to {owners[ident]}; do not move IDs between collections.')
            item['id'] = ident
            if ident in by_id:
                by_id[ident].update(item)
            else:
                records.append(item)
                by_id[ident] = item
                used_ids.add(ident)
                owners[ident] = collection_id
            if key:
                by_source[key] = by_id[ident]
        merged['items'] = records
        if existing:
            result['collections'][result['collections'].index(existing)] = merged
        else:
            result['collections'].append(merged)
        by_collection[collection_id] = merged
    result['next_item_number'] = max(next_number, max([int(ident[5:]) for ident in used_ids if re.fullmatch(r'ITEM-\d+', ident)] or [0]) + 1)
    return result


def historical_ids(root, data_dir=None, output=None):
    """Read existing storage without creating a database or changing review state."""
    data = Path(data_dir).expanduser().resolve() if data_dir else root / ('.issue-desk' if (root / '.issue-desk' / 'review.sqlite3').exists() else '.review-desk')
    selected = Path(output).expanduser().resolve() if output else root / ('selected-issues.md' if (root / 'selected-issues.md').exists() else 'selected-items.md')
    ids = set()
    database = data / 'review.sqlite3'
    if database.exists():
        try:
            connection = sqlite3.connect('file:' + quote(str(database), safe='/') + '?mode=ro', uri=True)
            try:
                tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                for table, column in (('reviews', 'id'), ('messages', 'issue'), ('processing', 'id'), ('selection_severity', 'id')):
                    if table in tables:
                        ids.update(row[0] for row in connection.execute(f'SELECT {column} FROM {table}') if isinstance(row[0], str))
            finally:
                connection.close()
        except sqlite3.Error as exc:
            raise ValueError('Could not read existing review identities safely; resolve the storage error before importing.') from exc
    if selected.exists():
        ids.update(re.findall(r'(?:^#{3,4} +|<!-- (?:issue-desk|review-desk):end )([A-Z][A-Z0-9-]*-\d+)(?=\s|$)', selected.read_text(), re.MULTILINE))
    return ids


def prepare(root, incoming, expected_revision=None, dry_run=False, data_dir=None, output=None):
    root = Path(root).expanduser().resolve()
    folder = root / '.review-desk'
    path = folder / 'workspace.json'
    if not root.is_dir():
        raise ValueError('Choose an existing workspace directory.')
    runtime = validator()
    validate = runtime.validate_manifest
    # The lock coordinates concurrent imports. The byte comparison also detects edits
    # by other writers made while this candidate was being prepared.
    folder.mkdir(mode=0o700, exist_ok=True)
    lock_fd = os.open(folder / '.workspace.lock', os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(lock_fd, 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        previous = path.read_bytes() if path.exists() else None
        if expected_revision is not None and expected_revision != revision(previous):
            raise ValueError('Workspace changed since it was read. Reload it before importing again.')
        current = json.loads(previous) if previous is not None else None
        if current is not None:
            validate(current)
        legacy_items, legacy_projects = runtime.load_reports(root)
        reserved = set(legacy_items) | historical_ids(root, data_dir, output)
        result = merge_document(current, incoming, reserved)
        items, _, collections = validate(result)
        if set(collections).intersection(project['id'] for project in legacy_projects) or set(items).intersection(legacy_items):
            raise ValueError('Prepared collections overlap existing audit reports. Use distinct collection and item IDs.')
        raw = (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode()
        if len(raw) > runtime.MAX_WORKSPACE_BYTES:
            raise ValueError('Prepared workspace must be smaller than 20 MB.')
        summary = {'path': str(path), 'collections': len(result['collections']),
                   'items': sum(len(c['items']) for c in result['collections']), 'revision': revision(raw)}
        if dry_run:
            return {**summary, 'written': False}
        if (path.read_bytes() if path.exists() else None) != previous:
            raise ValueError('Workspace changed during import. Reload it before importing again.')
        if previous is not None and previous != raw:
            atomic_write(folder / 'workspace.previous.json', previous)
        atomic_write(path, raw)
        return {**summary, 'written': True}


def atomic_write(path, raw):
    fd, filename = tempfile.mkstemp(prefix='.workspace-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(filename, path)
    finally:
        Path(filename).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--input', type=Path, required=True, help='Internal JSON prepared by Codex, not a required user input format')
    parser.add_argument('--expected-revision', help='SHA-256 of the previous manifest, or new if none exists')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--data-dir', type=Path, help='Existing review storage used by the server; read only to reserve IDs')
    parser.add_argument('--output', type=Path, help='Existing selected file used by the server; read only to reserve IDs')
    args = parser.parse_args()
    try:
        incoming = json.loads(args.input.read_text())
        print(json.dumps(prepare(args.root, incoming, args.expected_revision, args.dry_run, args.data_dir, args.output)))
    except (ValueError, OSError) as exc:
        parser.exit(1, f'Input preparation failed: {exc}\n')


if __name__ == '__main__':
    main()
