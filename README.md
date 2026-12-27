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

3. **Automated Daily 6:00 AM Scheduled Execution:**
   - Built-in scheduler daemon runs daily checks and cleanups at 6:00 AM automatically.
   - Configurable trigger time and target scope (all or specific machines) in the UI.
   - Includes standalone `run-daily-task.bat` for headless registration in Windows Task Scheduler or Linux cron.

4. **Automated Post-Cleanup Email Alerts:**
   - Automatically delivers an executive summary email after every scheduled (or manual) run.
   - Features key metric cards (Total Reclaimed Space, Scripts Processed, Target Machines).
   - Automatically attaches the full standalone interactive HTML tabular report and log file.
   - Built-in SMTP test button in the UI.

5. **Standardized Reports & Logging:**
   - Generates an interactive tabular HTML report for every task with the exact columns:
     ```
     Machine | Script Folder Name | Folder Path | File Type | Occurances | Status
     ```
   - Produces a companion execution log file with timestamps for full traceability.
   - Supports search/filter, print to PDF, and export.

---

## Directory Structure

```text
VuShed/
├── app.py                  # Flask Web UI server, REST API, & Scheduler engine
├── start-ui.bat            # One-click launcher for Windows (auto-opens browser)
├── start-ui.sh             # One-click launcher for Linux / macOS
├── run-daily-task.bat      # Headless runner for Windows Task Scheduler (6 AM)
├── run-daily-task.sh       # Headless runner for Linux cron
├── requirements.txt        # Dependencies (flask, paramiko)
├── .gitignore              # Ignores __pycache__, runtime logs, and reports
├── config/
│   ├── machines.json       # VM inventory configuration
│   └── settings.json       # Daily schedule and SMTP email settings
├── engine/
│   ├── scanner.py          # Script detection, classification & local cleaning engine
│   ├── ssh_client.py       # SSH client (Paramiko) with native PowerShell execution
│   ├── reporter.py         # Tabular HTML report & execution log generator
│   ├── scheduler.py        # Daily 6:00 AM automation daemon
│   └── notifier.py         # Formatted HTML email alert & attachment sender
├── templates/
│   └── index.html          # Responsive single-page dashboard UI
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
   - **Machine Label**: e.g., `VM0196PTLRG009 (VDI)`
   - **Host / IP**: IP address or hostname
   - **Connection Type**: `SSH` (for Linux / Windows OpenSSH) or `Local` (for local folders or mapped network shares)
   - **SSH Username & Password / Key**: Credentials for the target VM
   - **Script Search Roots**: Absolute paths to script directories (e.g. `C:\LoadRunner\Scripts` or `/home/perf/scripts`)
3. Click **Test Connection** to verify connectivity before running tasks.

---

## Setting Up Daily 6 AM Schedule & Email Notifications

Navigate to the **Schedule & Email Alerts** tab in the UI:

### Daily 6 AM Automation:
1. Toggle **Enable Daily Automated Schedule** to `ON`.
2. Set time to `06:00` (Default).
3. Select **Clean & Purge Mode**.
4. To test right away, click **Run Now (Test)**.

### Email Notifications:
1. Toggle **Enable Email Alerts** to `ON`.
2. Enter your SMTP details:
   - **SMTP Host**: e.g., `smtp.office365.com` or internal company mail relay (`mailrelay.corp.internal`).
   - **SMTP Port**: `587` (STARTTLS), `465` (SSL), or `25` (Internal relay).
   - **Sender (From)**: `vushed-alerts@company.com`
   - **Recipients (To)**: `perf-team@company.com, leads@company.com`
3. Click **Send Test Email** to verify delivery.
4. Click **Save All Settings**.

---

### Windows Task Scheduler (Headless 6 AM Setup)
If you want Windows to run VuShed at 6:00 AM automatically without having the browser or console open:
1. Open **Task Scheduler** on Windows (`taskschd.msc`).
2. Click **Create Basic Task** &rarr; Name it `VuShed-Daily-Cleanup`.
3. Trigger: **Daily at 6:00 AM**.
4. Action: **Start a program** &rarr; Browse and select `C:\MyHome\Rogers\GitHub\VuShed\run-daily-task.bat`.
5. Start in (optional): `C:\MyHome\Rogers\GitHub\VuShed`.
6. Click **Finish**.
