"""
Core engine for scanning and cleaning LoadRunner script folders
both locally and across remote Virtual Machines via SSH.
"""

import os
import re
import sys
import time
import stat
import fnmatch
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

# Protected patterns: NEVER delete these files
PROTECTED_EXTS = {'.usr', '.prm', '.dat', '.cfg', '.usp', '.h', '.bak', '.dat.idx'}
PROTECTED_BASENAMES = {'custom_body_variables'}

# Redundant file categories
CATEGORIES = {
    'Result Directories': {
        'type': 'dir',
        'patterns': ['result*', 'res*'],
        'desc': 'Snapshot and iteration result folders (result1, result2, res, etc.)'
    },
    'Replay Logs': {
        'type': 'file',
        'patterns': ['output.txt', 'output.bak', 'output', 'output.log'],
        'desc': 'Replay output logs'
    },
    'Driver Logs': {
        'type': 'file',
        'patterns': ['mdrv*.log', 'mdrv_cmd.txt', 'mdrv*', 'logfile.log', 'logfile'],
        'desc': 'Multi-threaded driver execution logs'
    },
    'Compiled C Artifacts': {
        'type': 'file',
        'patterns': ['pre_cci.c', 'combined_*.c', '*.ci'],
        'desc': 'C Command Interpreter pre-compiled actions and intermediate code'
    },
    'Compiler Metadata': {
        'type': 'file',
        'patterns': ['CompilerLogMetadata.xml', 'CompilerLogMetadata'],
        'desc': 'Script compilation logs and metadata'
    },
    'Transaction DB': {
        'type': 'file',
        'patterns': ['TransactionsData.db', 'TransactionsData'],
        'desc': 'Runtime transaction response times SQLite database'
    },
    'Replay Summary Reports': {
        'type': 'file',
        'patterns': ['ReplaySummaryReport.xml', 'ReplaySummaryReport'],
        'desc': 'Replay summary execution metrics'
    },
    'UI & Editor Cache': {
        'type': 'file',
        'patterns': [
            'Bookmarks.xml', 'Bookmarks',
            'Breakpoints.xml', 'Breakpoints',
            'UserTasks.xml', 'UserTasks',
            'OutputColoringDatabase.json',
            'options'
        ],
        'desc': 'VuGen debugging and editor highlighting cache'
    },
    'LRE / ALM Metadata': {
        'type': 'file',
        'patterns': ['ScriptUploadMetadata.xml', 'ScriptUploadMetadata'],
        'desc': 'LoadRunner Enterprise upload state metadata'
    },
    'Scratch Index & Pickles': {
        'type': 'file',
        'patterns': ['*.pickle', '*.idx'],
        'desc': 'Temporary parameter indices and runtime serialized states'
    }
}


def human_size(bytes_val: int) -> str:
    """Format bytes into human-readable representation."""
    if bytes_val < 1024:
        return f"{bytes_val} B"
    elif bytes_val < 1024 * 1024:
        return f"{bytes_val / 1024:.1f} KB"
    elif bytes_val < 1024 * 1024 * 1024:
        return f"{bytes_val / (1024 * 1024):.1f} MB"
    else:
        return f"{bytes_val / (1024 * 1024 * 1024):.2f} GB"


def is_protected_file(filename: str) -> bool:
    """Determine if a file is an essential LoadRunner source asset."""
    base = os.path.basename(filename)
    if base == 'output.bak':
        return False
    if base in PROTECTED_BASENAMES:
        return True
    _, ext = os.path.splitext(base)
    if ext.lower() in PROTECTED_EXTS:
        return True
    if base.endswith('.dat.idx'):
        return True
    if ext.lower() == '.c':
        if base == 'pre_cci.c' or base.startswith('combined_'):
            return False
        return True
    return False


def classify_junk_file(filename: str) -> Optional[str]:
    """Classify a file into one of the redundant categories, or None if kept."""
    base = os.path.basename(filename)
    if is_protected_file(base):
        return None

    for category, spec in CATEGORIES.items():
        if spec['type'] == 'file':
            for pat in spec['patterns']:
                if fnmatch.fnmatch(base.lower(), pat.lower()):
                    if pat == '*.idx' and base.endswith('.dat.idx'):
                        continue
                    return category
    return None


def is_junk_dir(dirname: str) -> bool:
    """Check if directory name matches redundant result folders."""
    base = os.path.basename(dirname.rstrip('/\\'))
    for pat in CATEGORIES['Result Directories']['patterns']:
        if fnmatch.fnmatch(base.lower(), pat.lower()):
            return True
    return False


SYSTEM_SKIP_DIRS = {
    '$recycle.bin', 'system volume information', 'windows', 'perflogs',
    'programdata', 'node_modules', '.git', '.svn'
}


class LocalScriptScanner:
    """Scans and cleans LoadRunner scripts on the local filesystem."""

    def __init__(self, logger_func=None):
        self.log = logger_func or print

    def find_script_folders(self, root_path: str) -> List[str]:
        """Find all folders containing at least one .usr file, safely ignoring OS system folders."""
        script_folders = []
        root = os.path.abspath(root_path)
        if not os.path.exists(root):
            self.log(f"Warning: Root path does not exist: {root}")
            return []

        for dirpath, dirnames, filenames in os.walk(root):
            # Prune result directories and Windows OS system folders
            dirnames[:] = [
                d for d in dirnames
                if not is_junk_dir(d) and d.lower() not in SYSTEM_SKIP_DIRS and not d.startswith('$')
            ]
            for f in filenames:
                if f.lower().endswith('.usr'):
                    script_folders.append(dirpath)
                    break
        return sorted(list(set(script_folders)))

    def inspect_script_folder(self, script_dir: str) -> Dict[str, Any]:
        """Scan a script directory and group redundant files by category."""
        script_name = os.path.basename(script_dir)
        usr_files = [f for f in os.listdir(script_dir) if f.lower().endswith('.usr')]
        if usr_files:
            script_name = os.path.splitext(usr_files[0])[0]

        category_items: Dict[str, List[Dict[str, Any]]] = {cat: [] for cat in CATEGORIES.keys()}

        # 1. Scan subdirectories for result folders
        try:
            entries = os.listdir(script_dir)
        except Exception as e:
            self.log(f"Error listing {script_dir}: {e}")
            return {
                'script_name': script_name,
                'script_path': script_dir,
                'categories': {},
                'error': str(e)
            }

        for entry in entries:
            full_path = os.path.join(script_dir, entry)
            if os.path.isdir(full_path) and not os.path.islink(full_path):
                if is_junk_dir(entry):
                    # Compute size
                    total_size = 0
                    file_count = 0
                    for dp, _, fns in os.walk(full_path):
                        for fn in fns:
                            try:
                                fp = os.path.join(dp, fn)
                                total_size += os.path.getsize(fp)
                                file_count += 1
                            except OSError:
                                pass
                    category_items['Result Directories'].append({
                        'path': full_path,
                        'name': entry,
                        'size': total_size,
                        'is_dir': True,
                        'file_count': file_count
                    })
            elif os.path.isfile(full_path) and not os.path.islink(full_path):
                cat = classify_junk_file(entry)
                if cat:
                    try:
                        sz = os.path.getsize(full_path)
                    except OSError:
                        sz = 0
                    category_items[cat].append({
                        'path': full_path,
                        'name': entry,
                        'size': sz,
                        'is_dir': False
                    })

        return {
            'script_name': script_name,
            'script_path': script_dir,
            'categories': category_items
        }

    def clean_script_folder(self, script_dir: str, inspection: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Safely delete redundant items identified during inspection."""
        results = []
        for category, items in inspection.get('categories', {}).items():
            if not items:
                continue
            cat_cleaned = 0
            cat_failed = 0
            cat_size = 0
            error_msgs = []

            for item in items:
                path = item['path']
                sz = item['size']
                try:
                    if item.get('is_dir'):
                        # Safe check: double check it does not contain a .usr
                        has_usr = False
                        for dp, _, fns in os.walk(path):
                            if any(f.lower().endswith('.usr') for f in fns):
                                has_usr = True
                                break
                        if has_usr:
                            cat_failed += 1
                            error_msgs.append(f"Safety skip: {os.path.basename(path)} contains .usr")
                            continue

                        # Delete directory tree
                        import shutil
                        shutil.rmtree(path)
                        cat_cleaned += 1
                        cat_size += sz
                    else:
                        # Double check protected status
                        if is_protected_file(path):
                            cat_failed += 1
                            error_msgs.append(f"Protected: {os.path.basename(path)}")
                            continue
                        os.remove(path)
                        cat_cleaned += 1
                        cat_size += sz
                except Exception as e:
                    cat_failed += 1
                    error_msgs.append(f"{os.path.basename(path)}: {str(e)}")

            results.append({
                'category': category,
                'cleaned_count': cat_cleaned,
                'failed_count': cat_failed,
                'reclaimed_size': cat_size,
                'errors': error_msgs
            })
        return results
