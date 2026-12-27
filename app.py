"""
VuShed - Multi-VM LoadRunner Script Cleanup & Redundant Files Manager
Flask Application providing Web UI, REST API, Background Task Execution,
and Reporting.
"""

import os
import sys
import json
import uuid
import time
import threading
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_from_directory, abort

from engine.scanner import LocalScriptScanner, human_size, CATEGORIES
from engine.ssh_client import RemoteVMClient
from engine.reporter import ExecutionReporter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_DIR = os.path.join(BASE_DIR, 'config')
REPORTS_DIR = os.path.join(BASE_DIR, 'reports')
LOGS_DIR = os.path.join(BASE_DIR, 'logs')
MACHINES_FILE = os.path.join(CONFIG_DIR, 'machines.json')

os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

app = Flask(__name__, template_folder='templates', static_folder='static')

# In-memory background task registry
TASKS = {}


def load_machines():
    if not os.path.exists(MACHINES_FILE):
        return []
    try:
        with open(MACHINES_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return []


def save_machines(machines):
    with open(MACHINES_FILE, 'w', encoding='utf-8') as f:
        json.dump(machines, f, indent=2)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/machines', methods=['GET'])
def get_machines():
    machines = load_machines()
    # Mask passwords when returning list
    safe_machines = []
    for m in machines:
        cp = dict(m)
        if cp.get('password'):
            cp['has_password'] = True
            cp['password'] = "••••••••"
        else:
            cp['has_password'] = False
        safe_machines.append(cp)
    return jsonify(safe_machines)


@app.route('/api/machines', methods=['POST'])
def add_or_update_machine():
    data = request.json or {}
    machines = load_machines()
    m_id = data.get('id') or f"vm-{uuid.uuid4().hex[:8]}"

    existing_idx = next((i for i, m in enumerate(machines) if m.get('id') == m_id), None)

    # Handle password preservation if not changed
    password = data.get('password', '')
    if password == "••••••••" and existing_idx is not None:
        password = machines[existing_idx].get('password', '')

    paths = data.get('paths', [])
    if isinstance(paths, str):
        paths = [p.strip() for p in paths.splitlines() if p.strip()]

    record = {
        'id': m_id,
        'name': data.get('name', 'Unnamed VM'),
        'host': data.get('host', 'localhost'),
        'port': int(data.get('port', 22)),
        'connection_type': data.get('connection_type', 'ssh'),
        'username': data.get('username', ''),
        'password': password,
        'key_file': data.get('key_file', ''),
        'paths': paths,
        'description': data.get('description', '')
    }

    if existing_idx is not None:
        machines[existing_idx] = record
    else:
        machines.append(record)

    save_machines(machines)
    return jsonify({'success': True, 'id': m_id})


@app.route('/api/machines/<machine_id>', methods=['DELETE'])
def delete_machine(machine_id):
    machines = load_machines()
    machines = [m for m in machines if m.get('id') != machine_id]
    save_machines(machines)
    return jsonify({'success': True})


@app.route('/api/machines/test', methods=['POST'])
def test_machine_connection():
    data = request.json or {}
    m_id = data.get('id')
    conn_type = data.get('connection_type', 'ssh')

    # Retrieve real password if masked
    password = data.get('password', '')
    if password == "••••••••" and m_id:
        machines = load_machines()
        found = next((m for m in machines if m.get('id') == m_id), None)
        if found:
            password = found.get('password', '')

    data['password'] = password

    if conn_type == 'local' or data.get('host') in ('localhost', '127.0.0.1'):
        return jsonify({
            'success': True,
            'message': 'Local execution verified',
            'latency_ms': 0.1,
            'os_info': sys.platform
        })

    client = RemoteVMClient(data)
    res = client.test_connection()
    return jsonify(res)


def run_task_worker(task_id, mode, machine_ids):
    """Worker thread that executes redundant files check or clean across selected machines."""
    task = TASKS[task_id]
    reporter = ExecutionReporter(task_id, mode, BASE_DIR)
    all_machines = load_machines()
    selected_machines = [m for m in all_machines if m.get('id') in machine_ids] if machine_ids else all_machines

    total_m = len(selected_machines)
    reporter.append_log(f"Starting {mode.upper()} mode on {total_m} target machine(s)...")

    task['status'] = 'running'
    task['log_file'] = reporter.log_filename

    for idx, machine in enumerate(selected_machines, start=1):
        m_name = machine.get('name', machine.get('host'))
        conn_type = machine.get('connection_type', 'ssh')
        paths = machine.get('paths', [])
        reporter.append_log(f"--- [{idx}/{total_m}] Processing Machine: {m_name} ({machine.get('host')}) ---")

        task['current_machine'] = m_name
        task['progress'] = int(((idx - 1) / total_m) * 100)

        if not paths:
            reporter.append_log(f"No scan paths configured for {m_name}. Skipping.")
            reporter.add_table_row(
                machine=m_name,
                script_name="N/A",
                folder_path="No paths configured",
                file_type="Configuration Warning",
                occurrences="0",
                status="Skipped (No Paths)",
                status_type="warning"
            )
            continue

        try:
            if conn_type == 'local' or machine.get('host') in ('localhost', '127.0.0.1'):
                # Local scanning
                scanner = LocalScriptScanner(logger_func=reporter.append_log)
                all_script_dirs = []
                for p in paths:
                    reporter.append_log(f"Scanning root path: {p}")
                    found = scanner.find_script_folders(p)
                    all_script_dirs.extend(found)

                all_script_dirs = sorted(list(set(all_script_dirs)))
                reporter.append_log(f"Found {len(all_script_dirs)} script folder(s) on {m_name}")

                if not all_script_dirs:
                    reporter.add_table_row(
                        machine=m_name,
                        script_name="N/A",
                        folder_path=", ".join(paths),
                        file_type="Script Scan",
                        occurrences="0 scripts found",
                        status="Clean / No Scripts",
                        status_type="clean"
                    )

                for s_dir in all_script_dirs:
                    inspection = scanner.inspect_script_folder(s_dir)
                    s_name = inspection['script_name']
                    categories = inspection.get('categories', {})

                    has_any_junk = any(len(items) > 0 for items in categories.values())

                    if not has_any_junk:
                        reporter.add_table_row(
                            machine=m_name,
                            script_name=s_name,
                            folder_path=s_dir,
                            file_type="None (All Clean)",
                            occurrences="0 files",
                            status="Clean" if mode == 'scan' else "Already Clean",
                            status_type="clean"
                        )
                    else:
                        if mode == 'clean':
                            clean_results = scanner.clean_script_folder(s_dir, inspection)
                            for cr in clean_results:
                                cat = cr['category']
                                cl_cnt = cr['cleaned_count']
                                fail_cnt = cr['failed_count']
                                rec_sz = cr['reclaimed_size']
                                if cl_cnt > 0:
                                    reporter.add_table_row(
                                        machine=m_name,
                                        script_name=s_name,
                                        folder_path=s_dir,
                                        file_type=cat,
                                        occurrences=f"{cl_cnt} purged ({human_size(rec_sz)})",
                                        status="Cleaned",
                                        raw_size=rec_sz,
                                        raw_count=cl_cnt,
                                        status_type="cleaned"
                                    )
                                if fail_cnt > 0:
                                    err_detail = "; ".join(cr.get('errors', []))
                                    reporter.add_table_row(
                                        machine=m_name,
                                        script_name=s_name,
                                        folder_path=s_dir,
                                        file_type=cat,
                                        occurrences=f"{fail_cnt} failed",
                                        status=f"Failed ({err_detail})",
                                        status_type="danger"
                                    )
                        else:
                            # Scan only mode
                            for cat, items in categories.items():
                                if not items:
                                    continue
                                count = len(items)
                                sz = sum(item.get('size', 0) for item in items)
                                is_dir = any(item.get('is_dir') for item in items)
                                label = f"{count} folder(s)" if is_dir else f"{count} file(s)"
                                reporter.add_table_row(
                                    machine=m_name,
                                    script_name=s_name,
                                    folder_path=s_dir,
                                    file_type=cat,
                                    occurrences=f"{label} ({human_size(sz)})",
                                    status="Redundant Detected",
                                    raw_size=sz,
                                    raw_count=count,
                                    status_type="warning"
                                )

            else:
                # Remote SSH scanning
                reporter.append_log(f"Connecting to remote VM {machine.get('host')}:{machine.get('port', 22)} as {machine.get('username')}...")
                remote_client = RemoteVMClient(machine, logger_func=reporter.append_log)
                remote_res = remote_client.run_remote_scan_clean(mode, paths)

                if 'error' in remote_res:
                    reporter.append_log(f"Remote error on {m_name}: {remote_res['error']}")
                    reporter.add_table_row(
                        machine=m_name,
                        script_name="Connection / Execution Error",
                        folder_path=", ".join(paths),
                        file_type="SSH Remote Error",
                        occurrences="N/A",
                        status=f"Error ({remote_res['error']})",
                        status_type="danger"
                    )
                    continue

                scripts = remote_res.get('scripts', [])
                reporter.append_log(f"Received {len(scripts)} script result(s) from {m_name}")

                if not scripts:
                    reporter.add_table_row(
                        machine=m_name,
                        script_name="N/A",
                        folder_path=", ".join(paths),
                        file_type="Script Scan",
                        occurrences="0 scripts found",
                        status="Clean / No Scripts",
                        status_type="clean"
                    )

                for sc in scripts:
                    s_name = sc.get('script_name', 'Unnamed')
                    s_path = sc.get('script_path', '')
                    categories = sc.get('categories', {})
                    clean_info = sc.get('clean_info', [])

                    has_any_junk = any(len(items) > 0 for items in categories.values())

                    if not has_any_junk:
                        reporter.add_table_row(
                            machine=m_name,
                            script_name=s_name,
                            folder_path=s_path,
                            file_type="None (All Clean)",
                            occurrences="0 files",
                            status="Clean" if mode == 'scan' else "Already Clean",
                            status_type="clean"
                        )
                    else:
                        if mode == 'clean':
                            for cr in clean_info:
                                cat = cr['category']
                                cl_cnt = cr['cleaned_count']
                                fail_cnt = cr['failed_count']
                                rec_sz = cr['reclaimed_size']
                                if cl_cnt > 0:
                                    reporter.add_table_row(
                                        machine=m_name,
                                        script_name=s_name,
                                        folder_path=s_path,
                                        file_type=cat,
                                        occurrences=f"{cl_cnt} purged ({human_size(rec_sz)})",
                                        status="Cleaned",
                                        raw_size=rec_sz,
                                        raw_count=cl_cnt,
                                        status_type="cleaned"
                                    )
                                if fail_cnt > 0:
                                    errs = "; ".join(cr.get('errors', []))
                                    reporter.add_table_row(
                                        machine=m_name,
                                        script_name=s_name,
                                        folder_path=s_path,
                                        file_type=cat,
                                        occurrences=f"{fail_cnt} failed",
                                        status=f"Failed ({errs})",
                                        status_type="danger"
                                    )
                        else:
                            for cat, items in categories.items():
                                if not items:
                                    continue
                                count = len(items)
                                sz = sum(item.get('size', 0) for item in items)
                                is_dir = any(item.get('is_dir') for item in items)
                                label = f"{count} folder(s)" if is_dir else f"{count} file(s)"
                                reporter.add_table_row(
                                    machine=m_name,
                                    script_name=s_name,
                                    folder_path=s_path,
                                    file_type=cat,
                                    occurrences=f"{label} ({human_size(sz)})",
                                    status="Redundant Detected",
                                    raw_size=sz,
                                    raw_count=count,
                                    status_type="warning"
                                )

        except Exception as e:
            reporter.append_log(f"Exception while processing {m_name}: {str(e)}")
            reporter.add_table_row(
                machine=m_name,
                script_name="Execution Exception",
                folder_path=", ".join(paths),
                file_type="Internal Error",
                occurrences="N/A",
                status=f"Error: {str(e)}",
                status_type="danger"
            )

    # Finalize report
    html_file = reporter.generate_html_report()
    task['status'] = 'completed'
    task['progress'] = 100
    task['report_file'] = html_file
    task['completed_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    task['log_entries'] = reporter.log_entries


@app.route('/api/execute', methods=['POST'])
def execute_task():
    data = request.json or {}
    mode = data.get('mode', 'scan')  # 'scan' or 'clean'
    machine_ids = data.get('machine_ids', [])

    task_id = f"task-{uuid.uuid4().hex[:8]}"
    TASKS[task_id] = {
        'id': task_id,
        'mode': mode,
        'status': 'queued',
        'progress': 0,
        'current_machine': 'Initializing...',
        'started_at': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        'report_file': None,
        'log_file': None,
        'log_entries': []
    }

    th = threading.Thread(target=run_task_worker, args=(task_id, mode, machine_ids), daemon=True)
    th.start()

    return jsonify({'success': True, 'task_id': task_id})


@app.route('/api/tasks/<task_id>', methods=['GET'])
def get_task_status(task_id):
    task = TASKS.get(task_id)
    if not task:
        abort(404, "Task not found")
    return jsonify(task)


@app.route('/api/reports', methods=['GET'])
def list_reports():
    reports = []
    if os.path.exists(REPORTS_DIR):
        for f in os.listdir(REPORTS_DIR):
            if f.endswith('.html'):
                fp = os.path.join(REPORTS_DIR, f)
                stat_res = os.stat(fp)
                reports.append({
                    'filename': f,
                    'size': stat_res.st_size,
                    'modified': datetime.fromtimestamp(stat_res.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    'mode': 'clean' if 'clean' in f else 'scan'
                })
    reports.sort(key=lambda x: x['modified'], reverse=True)
    return jsonify(reports)


@app.route('/reports/<path:filename>')
def serve_report(filename):
    return send_from_directory(REPORTS_DIR, filename)


@app.route('/logs/<path:filename>')
def serve_log(filename):
    return send_from_directory(LOGS_DIR, filename, mimetype='text/plain')


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5050))
    print(f"Starting VuShed on http://127.0.0.1:{port}")
    app.run(host='0.0.0.0', port=port, debug=False)
