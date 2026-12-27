"""
Scheduler module for VuShed.
Runs daily automated file check and cleanup tasks at the configured time (default 6:00 AM)
and triggers email alerts with attached HTML reports and logs.
"""

import os
import json
import time
import uuid
import threading
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Callable


class VuShedScheduler:
    """Background daily job scheduler for VuShed."""

    def __init__(self, base_dir: str, execute_task_func: Callable, logger_func=None):
        self.base_dir = base_dir
        self.execute_task_func = execute_task_func
        self.log = logger_func or print
        self.config_file = os.path.join(base_dir, 'config', 'settings.json')
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self.last_run_date: Optional[str] = None

    def load_settings(self) -> Dict[str, Any]:
        """Load schedule and email configuration from settings.json."""
        if not os.path.exists(self.config_file):
            return {
                'schedule': {'enabled': True, 'time': '06:00', 'mode': 'clean', 'target_machines': 'all'},
                'email': {'enabled': False}
            }
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.log(f"Error loading settings.json: {e}")
            return {'schedule': {'enabled': True, 'time': '06:00', 'mode': 'clean'}, 'email': {'enabled': False}}

    def save_settings(self, settings: Dict[str, Any]):
        """Persist settings to settings.json."""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(settings, f, indent=2)
        except Exception as e:
            self.log(f"Error saving settings.json: {e}")

    def calculate_next_run(self, target_time_str: str) -> str:
        """Calculate the next upcoming execution datetime string."""
        now = datetime.now()
        try:
            target_hour, target_minute = map(int, target_time_str.split(':'))
        except Exception:
            target_hour, target_minute = 6, 0

        next_run = now.replace(hour=target_hour, minute=target_minute, second=0, microsecond=0)
        if next_run <= now:
            next_run += timedelta(days=1)

        return next_run.strftime("%Y-%m-%d %H:%M:%S")

    def start(self):
        """Start the background scheduler daemon thread."""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="VuShedSchedulerThread")
        self._thread.start()
        settings = self.load_settings()
        sched = settings.get('schedule', {})
        t = sched.get('time', '06:00')
        self.log(f"[Scheduler] Daily automation scheduler active. Configured for {t} daily (Enabled: {sched.get('enabled', True)})")

    def stop(self):
        """Stop scheduler daemon."""
        self._running = False

    def _run_loop(self):
        """Continuous loop checking every 20 seconds for scheduled 06:00 AM trigger."""
        while self._running:
            try:
                settings = self.load_settings()
                sched = settings.get('schedule', {})

                if sched.get('enabled', True):
                    now = datetime.now()
                    current_time_str = now.strftime("%H:%M")
                    target_time_str = sched.get('time', '06:00')
                    today_str = now.strftime("%Y-%m-%d")

                    # Check if time matches and we haven't run today yet
                    if current_time_str == target_time_str and self.last_run_date != today_str:
                        self.log(f"[Scheduler] Triggering scheduled daily run at {now.strftime('%Y-%m-%d %H:%M:%S')}")
                        self.last_run_date = today_str
                        self.trigger_scheduled_job(is_manual_trigger=False)

                    # Update next_run in settings if missing or stale
                    calc_next = self.calculate_next_run(target_time_str)
                    if sched.get('next_run') != calc_next:
                        sched['next_run'] = calc_next
                        settings['schedule'] = sched
                        self.save_settings(settings)

            except Exception as e:
                self.log(f"[Scheduler Exception] {e}")

            time.sleep(20)

    def trigger_scheduled_job(self, is_manual_trigger=False) -> str:
        """Execute scheduled task and send email alert."""
        settings = self.load_settings()
        sched = settings.get('schedule', {})
        mode = sched.get('mode', 'clean')
        machine_ids = sched.get('selected_machine_ids', [])

        task_id = f"sched-{uuid.uuid4().hex[:8]}"
        self.log(f"[Scheduler] Executing scheduled task ID: {task_id} (Mode: {mode})")

        # Execute task worker
        def on_complete_callback(task_record, reporter):
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            settings = self.load_settings()
            settings['schedule']['last_run'] = now_str
            settings['schedule']['next_run'] = self.calculate_next_run(settings['schedule'].get('time', '06:00'))
            self.save_settings(settings)

            email_cfg = settings.get('email', {})
            should_email = email_cfg.get('enabled', False) and (
                email_cfg.get('send_on_scheduled', True) or (is_manual_trigger and email_cfg.get('send_on_manual', False))
            )

            if should_email:
                self.log(f"[Scheduler] Sending post-cleanup notification email...")
                from .notifier import EmailNotifier
                notifier = EmailNotifier(email_cfg, logger_func=self.log)

                summary_stats = {
                    'distinct_machines': len(set(r['machine'] for r in reporter.rows)) if reporter.rows else 0,
                    'distinct_scripts': len(set((r['machine'], r['folder_path']) for r in reporter.rows)) if reporter.rows else 0,
                    'total_size': sum(r.get('raw_size', 0) for r in reporter.rows),
                    'total_items': sum(r.get('raw_count', 0) for r in reporter.rows),
                    'duration_sec': round(time.time() - reporter.start_time, 2)
                }

                html_path = reporter.html_path if email_cfg.get('attach_html_report', True) else None
                log_path = reporter.log_path if email_cfg.get('attach_log_file', False) else None

                ok, email_msg = notifier.send_task_report_email(
                    task_id=task_id,
                    mode=mode,
                    summary_stats=summary_stats,
                    rows=reporter.rows,
                    html_report_path=html_path,
                    log_path=log_path
                )
                if ok:
                    reporter.append_log(f"Automated email delivered: {email_msg}")
                else:
                    reporter.append_log(f"Email delivery note: {email_msg}")

        # Start execution in background
        threading.Thread(
            target=self.execute_task_func,
            args=(task_id, mode, machine_ids, on_complete_callback),
            daemon=True
        ).start()

        return task_id
