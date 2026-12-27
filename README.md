# VuShed — Multi-VM LoadRunner Script Cleanup & Redundant Files Manager

**VuShed** is a centralized dashboard and automation utility to audit and shed redundant runtime files from LoadRunner script folders across multiple Virtual Machines (Linux / Windows Load Generators, VuGen Controller machines, or Local/Network shares).

---

## Key Capabilities

1. **Centralized Web UI on Any Machine:**
   - Configure and manage an inventory of all your Virtual Machines / Load Generators.
   - Built-in connectivity test (ping, latency, remote OS detection).
   - Select specific machines or run across the entire cluster with one click.

2. **Two Core Operational Modes:**
   - **Mode 1: Redundant Files Check (Audit / Dry-Run Scan)**
     - Scans script folders across selected VMs for temporary runtime artifacts, replay logs, driver logs, transaction databases, and compile caches.
     - Quantifies occurrences, file counts, and disk space wasted without modifying or deleting any files.
   - **Mode 2: Clean & Purge Mode**
     - Safely purges identified redundant files and result directories.
     - Strictly protects all essential script assets: `.usr`, `.prm`, `.dat`, `.cfg`, `.usp`, `.h`, `.bak`, `*.dat.idx`, `custom_body_variables`, and real `Action.c` files.

3. **Standardized Reports & Logging:**
   - Generates an interactive tabular HTML report for every task with the exact columns:
     ```
     Machine | Script Folder Name | Folder Path | File Type | Occurances | Status
     ```
   - Produces a companion execution log file with timestamps for full traceability.
   - Supports search/filter, print to PDF, and export.

---

## Directory Structure

```text
loadrunner-multi-vm-cleanup/
├── app.py                  # Flask Web UI server & REST API
├── start-ui.bat            # One-click launcher for Windows (opens browser)
├── start-ui.sh             # One-click launcher for Linux / macOS
├── config/
│   └── machines.json       # VM inventory configuration
├── engine/
│   ├── scanner.py          # Script detection, classification & local cleaning engine
│   ├── ssh_client.py       # SSH client (Paramiko) with remote execution
│   └── reporter.py         # HTML report & log file generator
├── templates/
│   └── index.html          # Responsive single-page application dashboard
├── reports/                # Output directory for HTML tabular reports
├── logs/                   # Output directory for execution logs
└── demo-scripts/           # Ready-to-test mock LoadRunner scripts
```

---

## Getting Started

### 1. Launch the UI

* **On Windows:**
  Double-click `start-ui.bat` (or run `python app.py` in terminal).
* **On Linux / macOS:**
  Run `bash start-ui.sh` or `python3 app.py`.

The web interface will automatically open at:
```
http://127.0.0.1:5050
```

---

## Adding Your Target Machines

Navigate to the **VM Inventory** tab:
1. Click **Add Machine**.
2. Enter:
   - **Machine Label**: e.g., `LG-Linux-01`
   - **Host / IP**: IP address or hostname
   - **Connection Type**: `SSH` (for Linux / Windows OpenSSH) or `Local` (for local folders or mapped network shares)
   - **SSH Username & Password / Key**: Credentials for the target VM
   - **Script Search Roots**: Absolute paths to script directories (e.g. `/home/perfuser/LoadRunner/scripts`)
3. Click **Test Connection** to verify connectivity before running tasks.
