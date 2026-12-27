"""
Email notification module for VuShed.
Sends formatted HTML execution summaries with attached HTML reports and logs
via SMTP.
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple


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


class EmailNotifier:
    """Handles sending LoadRunner cleanup report summaries over SMTP."""

    def __init__(self, email_config: Dict[str, Any], logger_func=None):
        self.config = email_config
        self.log = logger_func or print
        self.smtp_host = email_config.get('smtp_host', '').strip()
        self.smtp_port = int(email_config.get('smtp_port', 25))
        self.use_tls = bool(email_config.get('use_tls', False))
        self.use_ssl = bool(email_config.get('use_ssl', False))
        self.username = email_config.get('username', '').strip()
        self.password = email_config.get('password', '')
        self.from_address = email_config.get('from_address', 'vushed-alerts@company.com').strip()
        self.to_addresses = email_config.get('to_addresses', [])
        if isinstance(self.to_addresses, str):
            self.to_addresses = [a.strip() for a in self.to_addresses.split(',') if a.strip()]

    def test_connection(self, recipient: Optional[str] = None) -> Tuple[bool, str]:
        """Verify SMTP connectivity and send a test email."""
        if not self.smtp_host:
            return False, "SMTP Host is not configured."

        target_recipient = recipient or (self.to_addresses[0] if self.to_addresses else self.from_address)
        if not target_recipient:
            return False, "No recipient email address specified for test."

        msg = MIMEMultipart('alternative')
        msg['Subject'] = "[VuShed] Test Email Notification - Connectivity Verified"
        msg['From'] = self.from_address
        msg['To'] = target_recipient

        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; background-color: #f8fafc; color: #1e293b; padding: 24px;">
  <div style="max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 12px; padding: 28px; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px rgba(0,0,0,0.05);">
    <div style="background: linear-gradient(135deg, #1e1b4b, #312e81); color: #ffffff; padding: 20px; border-radius: 8px; text-align: center;">
      <h2 style="margin: 0; font-size: 22px; font-weight: bold;">VuShed Email Alert Test</h2>
      <p style="margin: 6px 0 0; font-size: 13px; color: #c7d2fe;">Multi-VM LoadRunner Redundant Files Manager</p>
    </div>
    <div style="padding: 24px 0 12px;">
      <p style="font-size: 14px; line-height: 1.6;">Hello,</p>
      <p style="font-size: 14px; line-height: 1.6;">This is a test message from <strong>VuShed</strong> confirming that your SMTP server configuration is working properly.</p>
      <table style="width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 13px;">
        <tr><td style="padding: 8px 0; color: #64748b; border-bottom: 1px solid #f1f5f9;">SMTP Host:</td><td style="padding: 8px 0; font-weight: bold; border-bottom: 1px solid #f1f5f9;">{self.smtp_host}:{self.smtp_port}</td></tr>
        <tr><td style="padding: 8px 0; color: #64748b; border-bottom: 1px solid #f1f5f9;">TLS / SSL:</td><td style="padding: 8px 0; font-weight: bold; border-bottom: 1px solid #f1f5f9;">{'TLS' if self.use_tls else ('SSL' if self.use_ssl else 'Plain')}</td></tr>
        <tr><td style="padding: 8px 0; color: #64748b;">Timestamp:</td><td style="padding: 8px 0; font-weight: bold;">{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</td></tr>
      </table>
    </div>
    <div style="border-top: 1px solid #e2e8f0; padding-top: 16px; margin-top: 20px; text-align: center; color: #94a3b8; font-size: 11px;">
      VuShed &bull; Automated Daily LoadRunner Cleanup & Storage Reclaim
    </div>
  </div>
</body>
</html>"""
        msg.attach(MIMEText(html_body, 'html'))

        try:
            self._send_mail(msg, [target_recipient])
            return True, f"Test email sent successfully to {target_recipient}"
        except Exception as e:
            return False, f"SMTP Error: {str(e)}"

    def send_task_report_email(self, task_id: str, mode: str, summary_stats: Dict[str, Any],
                              rows: List[Dict[str, Any]], html_report_path: Optional[str] = None,
                              log_path: Optional[str] = None) -> Tuple[bool, str]:
        """Send execution summary email with optional attachments."""
        if not self.config.get('enabled', False):
            return False, "Email notifications are disabled in settings."
        if not self.smtp_host or not self.to_addresses:
            return False, "SMTP Host or recipient addresses not configured."

        mode_title = "Daily Clean & Purge" if mode == 'clean' else "Daily Redundant Files Audit"
        metric_size = summary_stats.get('total_size', 0)
        formatted_size = human_size(metric_size)

        subject = f"[VuShed] {mode_title} Complete — {formatted_size} {'Reclaimed' if mode == 'clean' else 'Identified'}"

        msg = MIMEMultipart()
        msg['Subject'] = subject
        msg['From'] = self.from_address
        msg['To'] = ", ".join(self.to_addresses)

        # Build table rows for top results (up to 15 rows)
        preview_rows = rows[:20]
        table_rows_html = []
        for r in preview_rows:
            st_color = "#10b981" if "clean" in r['status'].lower() else ("#f59e0b" if "redundant" in r['status'].lower() else "#ef4444")
            table_rows_html.append(f"""
            <tr style="border-bottom: 1px solid #e2e8f0; font-size: 12px;">
              <td style="padding: 10px 12px; font-weight: bold; color: #1e293b;">{r['machine']}</td>
              <td style="padding: 10px 12px; font-family: monospace; color: #4f46e5;">{r['script_name']}</td>
              <td style="padding: 10px 12px; color: #475569;">{r['file_type']}</td>
              <td style="padding: 10px 12px; color: #334155; font-weight: 500;">{r['occurrences']}</td>
              <td style="padding: 10px 12px;"><span style="display: inline-block; padding: 2px 8px; border-radius: 9999px; font-size: 11px; font-weight: bold; color: {st_color}; background-color: #f1f5f9;">{r['status']}</span></td>
            </tr>
            """)

        remaining_count = len(rows) - len(preview_rows)
        more_notice = f"<p style='color: #64748b; font-size: 12px; text-align: center; margin-top: 12px;'>... and {remaining_count} more item(s). See the attached full HTML report.</p>" if remaining_count > 0 else ""

        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f1f5f9; color: #0f172a; margin: 0; padding: 24px;">
  <div style="max-width: 760px; margin: 0 auto; background: #ffffff; border-radius: 16px; overflow: hidden; border: 1px solid #e2e8f0; box-shadow: 0 10px 25px -5px rgba(0,0,0,0.05);">
    
    <!-- Top Banner -->
    <div style="background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 50%, #312e81 100%); color: #ffffff; padding: 32px 28px;">
      <div style="display: inline-block; background: rgba(255,255,255,0.15); padding: 4px 10px; border-radius: 6px; font-size: 11px; font-weight: bold; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 12px;">
        {mode.upper()} MODE &bull; TASK {task_id}
      </div>
      <h1 style="margin: 0; font-size: 24px; font-weight: 800; tracking-tight: -0.025em;">
        VuShed: LoadRunner Scripts Cleanup Summary
      </h1>
      <p style="margin: 8px 0 0; font-size: 13px; color: #cbd5e1;">
        Completed at {datetime.now().strftime('%b %d, %Y %I:%M:%S %p')} &bull; Duration: {summary_stats.get('duration_sec', 0)}s
      </p>

      <!-- Key Metrics Row -->
      <table style="width: 100%; border-collapse: separate; border-spacing: 12px 0; margin-top: 24px;">
        <tr>
          <td style="background: rgba(255,255,255,0.1); border-radius: 10px; padding: 12px 16px; width: 25%;">
            <div style="font-size: 11px; color: #c7d2fe;">Target Machines</div>
            <div style="font-size: 20px; font-weight: bold; color: #ffffff; margin-top: 4px;">{summary_stats.get('distinct_machines', 0)}</div>
          </td>
          <td style="background: rgba(255,255,255,0.1); border-radius: 10px; padding: 12px 16px; width: 25%;">
            <div style="font-size: 11px; color: #c7d2fe;">VuGen Scripts</div>
            <div style="font-size: 20px; font-weight: bold; color: #ffffff; margin-top: 4px;">{summary_stats.get('distinct_scripts', 0)}</div>
          </td>
          <td style="background: rgba(255,255,255,0.1); border-radius: 10px; padding: 12px 16px; width: 25%;">
            <div style="font-size: 11px; color: #c7d2fe;">Items Processed</div>
            <div style="font-size: 20px; font-weight: bold; color: #ffffff; margin-top: 4px;">{summary_stats.get('total_items', 0)}</div>
          </td>
          <td style="background: rgba(255,255,255,0.1); border-radius: 10px; padding: 12px 16px; width: 25%;">
            <div style="font-size: 11px; color: #c7d2fe;">{'Space Reclaimed' if mode == 'clean' else 'Redundant Space'}</div>
            <div style="font-size: 20px; font-weight: bold; color: {'#34d399' if mode == 'clean' else '#fbbf24'}; margin-top: 4px;">{formatted_size}</div>
          </td>
        </tr>
      </table>
    </div>

    <!-- Body Content -->
    <div style="padding: 28px;">
      <h3 style="margin: 0 0 14px; font-size: 14px; font-weight: 700; text-transform: uppercase; color: #475569; letter-spacing: 0.05em;">
        Execution Breakdown
      </h3>

      <table style="width: 100%; border-collapse: collapse; border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden; text-align: left;">
        <thead>
          <tr style="background-color: #f8fafc; border-bottom: 2px solid #e2e8f0; font-size: 11px; font-weight: bold; color: #64748b; text-transform: uppercase;">
            <th style="padding: 10px 12px;">Machine</th>
            <th style="padding: 10px 12px;">Script Name</th>
            <th style="padding: 10px 12px;">File Type</th>
            <th style="padding: 10px 12px;">Occurrences</th>
            <th style="padding: 10px 12px;">Status</th>
          </tr>
        </thead>
        <tbody>
          {''.join(table_rows_html) if table_rows_html else '<tr><td colspan="5" style="padding: 20px; text-align: center; color: #94a3b8;">No items processed.</td></tr>'}
        </tbody>
      </table>
      {more_notice}

      <div style="background-color: #f8fafc; border-radius: 10px; padding: 16px; margin-top: 24px; border: 1px solid #e2e8f0;">
        <h4 style="margin: 0 0 6px; font-size: 13px; font-weight: bold; color: #1e293b;">Attached Deliverables:</h4>
        <p style="margin: 0; font-size: 12px; color: #64748b;">
          The full standalone interactive HTML tabular report is attached to this email. Open it in any browser for interactive filtering, sorting, and printing.
        </p>
      </div>
    </div>

    <!-- Footer -->
    <div style="background-color: #f8fafc; border-top: 1px solid #e2e8f0; padding: 20px 28px; text-align: center; font-size: 12px; color: #94a3b8;">
      VuShed &bull; Automated Multi-VM LoadRunner Script Cleanup Utility &bull; Triggered by Daily Scheduler (06:00 AM)
    </div>

  </div>
</body>
</html>"""

        msg.attach(MIMEText(html_body, 'html'))

        # Attach HTML Report
        if self.config.get('attach_html_report', True) and html_report_path and os.path.exists(html_report_path):
            try:
                with open(html_report_path, 'rb') as f:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    filename = os.path.basename(html_report_path)
                    part.add_header('Content-Disposition', f'attachment; filename="{filename}"')
                    msg.attach(part)
            except Exception as e:
                self.log(f"Warning: Failed to attach HTML report to email: {e}")

        # Attach Log File if requested
        if self.config.get('attach_log_file', False) and log_path and os.path.exists(log_path):
            try:
                with open(log_path, 'rb') as f:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    filename = os.path.basename(log_path)
                    part.add_header('Content-Disposition', f'attachment; filename="{filename}"')
                    msg.attach(part)
            except Exception as e:
                self.log(f"Warning: Failed to attach log file to email: {e}")

        try:
            self._send_mail(msg, self.to_addresses)
            self.log(f"Notification email successfully sent to {', '.join(self.to_addresses)}")
            return True, f"Email sent to {len(self.to_addresses)} recipient(s)"
        except Exception as e:
            err_msg = f"Failed to send email alert: {str(e)}"
            self.log(f"[EMAIL ERROR] {err_msg}")
            return False, err_msg

    def _send_mail(self, msg: MIMEMultipart, recipients: List[str]):
        """Establish SMTP connection and deliver the email message."""
        if self.use_ssl:
            server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=20)
        else:
            server = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=20)

        try:
            server.ehlo()
            if self.use_tls and not self.use_ssl:
                server.starttls()
                server.ehlo()

            if self.username and self.password:
                server.login(self.username, self.password)

            server.sendmail(self.from_address, recipients, msg.as_string())
        finally:
            try:
                server.quit()
            except Exception:
                pass
