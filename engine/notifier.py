"""
Email notification module for VuShed with Rogers corporate styling.
Sends professional HTML execution summaries with attached HTML reports and logs
optimized for 100% compatibility with Microsoft Outlook desktop and web.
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
    """Handles sending LoadRunner cleanup report summaries over SMTP with Rogers branding."""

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
        """Verify SMTP connectivity and send a centered test email with Rogers branding."""
        if not self.smtp_host:
            return False, "SMTP Host is not configured."

        target_recipient = recipient or (self.to_addresses[0] if self.to_addresses else self.from_address)
        if not target_recipient:
            return False, "No recipient email address specified for test."

        msg = MIMEMultipart('alternative')
        msg['Subject'] = "[VuShed] Rogers SMTP Relay Test - Verified"
        msg['From'] = self.from_address
        msg['To'] = target_recipient

        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: Arial, Helvetica, sans-serif; background-color: #f1f5f9; color: #111827; margin: 0; padding: 24px 0;">
  <center style="width: 100%; background-color: #f1f5f9;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#f1f5f9">
      <tr>
        <td align="center" style="padding: 10px;">
          <!--[if (gte mso 9)|(IE)]>
          <table role="presentation" width="600" align="center" cellpadding="0" cellspacing="0" border="0"><tr><td>
          <![endif]-->
          <table role="presentation" width="600" align="center" cellpadding="0" cellspacing="0" border="0" style="max-width: 600px; width: 100%; margin: 0 auto; background-color: #ffffff; border-radius: 8px; border: 1px solid #cbd5e1; overflow: hidden;">
            <tr>
              <td bgcolor="#DA291C" style="background-color: #DA291C; padding: 22px 26px; color: #ffffff; text-align: left;">
                <div style="font-size: 11px; font-weight: bold; text-transform: uppercase; letter-spacing: 1px; color: #fee2e2;">ROGERS PERFORMANCE ENGINEERING &bull; VUSHED</div>
                <h2 style="margin: 6px 0 0; font-size: 20px; font-weight: bold; color: #ffffff;">SMTP Email Notification Verified</h2>
              </td>
            </tr>
            <tr>
              <td style="padding: 24px 26px;">
                <p style="font-size: 14px; line-height: 1.5; margin: 0 0 16px; color: #1e293b;">Hello,</p>
                <p style="font-size: 14px; line-height: 1.5; margin: 0 0 16px; color: #1e293b;">
                  This email confirms that the <strong>Rogers SMTP Relay</strong> integration for <strong>VuShed</strong> is active and delivering messages correctly.
                </p>
                <table role="presentation" width="100%" cellpadding="8" cellspacing="0" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; font-size: 13px; margin: 16px 0;">
                  <tr><td style="color: #64748b; width: 35%; border-bottom: 1px solid #e2e8f0;">SMTP Host:</td><td style="font-weight: bold; color: #1e293b; border-bottom: 1px solid #e2e8f0;">{self.smtp_host}:{self.smtp_port}</td></tr>
                  <tr><td style="color: #64748b; border-bottom: 1px solid #e2e8f0;">Security:</td><td style="font-weight: bold; color: #1e293b; border-bottom: 1px solid #e2e8f0;">{'STARTTLS' if self.use_tls else ('SSL' if self.use_ssl else 'Plain Relay')}</td></tr>
                  <tr><td style="color: #64748b;">Timestamp:</td><td style="font-weight: bold; color: #1e293b;">{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</td></tr>
                </table>
                <p style="font-size: 13px; color: #475569; margin: 0;">
                  Automated daily file check and cleanup reports will now be delivered to this address.
                </p>
              </td>
            </tr>
            <tr>
              <td bgcolor="#f8fafc" style="background-color: #f8fafc; border-top: 3px solid #DA291C; padding: 14px 26px; text-align: center; color: #64748b; font-size: 11px;">
                Rogers Performance Engineering &bull; VuShed Automated LoadRunner Storage Reclaim
              </td>
            </tr>
          </table>
          <!--[if (gte mso 9)|(IE)]>
          </td></tr></table>
          <![endif]-->
        </td>
      </tr>
    </table>
  </center>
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
        """Send centered, professional Rogers-branded email with spacious column widths and 1 row per script."""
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

        # Build clean table rows (1 row per script with spacious column styling)
        preview_rows = rows[:30]
        table_rows_html = []
        for idx, r in enumerate(preview_rows):
            bg_color = "#ffffff" if idx % 2 == 0 else "#f8fafc"

            # Status styling
            st_text = r.get('status', 'Clean')
            if 'clean' in st_text.lower():
                badge_style = "color: #15803d; background-color: #dcfce7; border: 1px solid #86efac;"
            elif 'redundant' in st_text.lower():
                badge_style = "color: #b45309; background-color: #fef3c7; border: 1px solid #fde68a;"
            else:
                badge_style = "color: #b91c1c; background-color: #fee2e2; border: 1px solid #fca5a5;"

            # File types list
            ft_raw = r.get('file_type_raw', [])
            if ft_raw and ft_raw != ['None (All Clean)']:
                ft_display = "".join(f"<div style='margin: 3px 0; white-space: nowrap;'>&bull; {item}</div>" for item in ft_raw)
            else:
                ft_display = "<span style='color: #15803d; font-weight: bold;'>None (All Clean)</span>"

            # Occurrences list
            occ_raw = r.get('occurrences_raw', [])
            total_sum = r.get('total_summary', '')
            if occ_raw and occ_raw != ['0 files (0 B)']:
                occ_lines = [f"<div style='margin: 3px 0; white-space: nowrap;'>{item}</div>" for item in occ_raw]
                if total_sum:
                    occ_lines.append(f"<div style='font-weight: bold; color: #DA291C; margin-top: 6px; padding-top: 4px; border-top: 1px solid #e2e8f0; white-space: nowrap;'>{total_sum}</div>")
                occ_display = "".join(occ_lines)
            else:
                occ_display = "<span style='color: #64748b;'>0 files (0 B)</span>"

            table_rows_html.append(f"""
            <tr bgcolor="{bg_color}" style="background-color: {bg_color}; border-bottom: 1px solid #e2e8f0; font-size: 12px; vertical-align: top;">
              <td width="15%" style="padding: 10px 12px; font-weight: bold; color: #0f172a; white-space: nowrap; vertical-align: top;">{r['machine']}</td>
              <td width="28%" style="padding: 10px 12px; font-family: Consolas, Monaco, monospace; color: #DA291C; font-weight: bold; word-break: break-all; vertical-align: top;">{r['script_name']}</td>
              <td width="25%" style="padding: 10px 12px; color: #1e293b; vertical-align: top;">{ft_display}</td>
              <td width="22%" style="padding: 10px 12px; color: #334155; vertical-align: top;">{occ_display}</td>
              <td width="10%" style="padding: 10px 12px; white-space: nowrap; text-align: center; vertical-align: top;">
                <span style="display: inline-block; padding: 3px 8px; border-radius: 4px; font-size: 11px; font-weight: bold; {badge_style}">
                  {st_text}
                </span>
              </td>
            </tr>
            """)

        remaining_count = len(rows) - len(preview_rows)
        more_notice = f"<p style='color: #64748b; font-size: 12px; text-align: center; margin-top: 12px; margin-bottom: 0;'>... and {remaining_count} additional script(s). See the attached full HTML report.</p>" if remaining_count > 0 else ""

        metric_heading = "Space Reclaimed" if mode == 'clean' else "Redundant Space Found"

        # Centered, Spacious, Bulletproof Outlook-compatible HTML table structure
        html_body = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>VuShed Report</title>
</head>
<body style="font-family: Arial, Helvetica, sans-serif; background-color: #f1f5f9; color: #111827; margin: 0; padding: 24px 0;">
  
  <!-- Outer Centering Container Table (Centers in all Outlook versions) -->
  <center style="width: 100%; background-color: #f1f5f9;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#f1f5f9" style="background-color: #f1f5f9; width: 100%;">
      <tr>
        <td align="center" style="padding: 10px 15px;">

          <!--[if (gte mso 9)|(IE)]>
          <table role="presentation" width="980" align="center" cellpadding="0" cellspacing="0" border="0"><tr><td>
          <![endif]-->

          <!-- Main Email Container Table (Centered with max-width: 980px) -->
          <table role="presentation" width="980" align="center" cellpadding="0" cellspacing="0" border="0" style="max-width: 980px; width: 100%; margin: 0 auto; background-color: #ffffff; border-radius: 8px; border: 1px solid #cbd5e1; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">
            
            <!-- Rogers Corporate Red Header Banner -->
            <tr>
              <td bgcolor="#DA291C" style="background-color: #DA291C; padding: 26px 32px; color: #ffffff; text-align: left;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                  <tr>
                    <td>
                      <div style="font-size: 11px; font-weight: bold; text-transform: uppercase; letter-spacing: 1.2px; color: #fee2e2;">
                        ROGERS PERFORMANCE ENGINEERING &bull; VUSHED AUTOMATION
                      </div>
                      <h1 style="margin: 6px 0 0; font-size: 22px; font-weight: bold; color: #ffffff; line-height: 1.3;">
                        LoadRunner Scripts Redundant Files Report
                      </h1>
                      <p style="margin: 6px 0 0; font-size: 13px; color: #fee2e2;">
                        Task: <strong>{task_id}</strong> &bull; Completed: <strong>{datetime.now().strftime('%b %d, %Y %I:%M:%S %p')}</strong> &bull; Duration: <strong>{summary_stats.get('duration_sec', 0)}s</strong>
                      </p>
                    </td>
                  </tr>
                </table>
              </td>
            </tr>

            <!-- Metric Summary Cards (Solid background for Outlook compatibility) -->
            <tr>
              <td style="padding: 24px 32px 12px;">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                  <tr>
                    <td width="23%" bgcolor="#f8fafc" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 14px 16px; text-align: left;">
                      <div style="font-size: 10px; font-weight: bold; text-transform: uppercase; color: #64748b; letter-spacing: 0.5px;">Target Machines</div>
                      <div style="font-size: 22px; font-weight: bold; color: #0f172a; margin-top: 4px;">{summary_stats.get('distinct_machines', 0)}</div>
                    </td>
                    <td width="2%">&nbsp;</td>
                    <td width="23%" bgcolor="#f8fafc" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 14px 16px; text-align: left;">
                      <div style="font-size: 10px; font-weight: bold; text-transform: uppercase; color: #64748b; letter-spacing: 0.5px;">VuGen Scripts</div>
                      <div style="font-size: 22px; font-weight: bold; color: #0f172a; margin-top: 4px;">{summary_stats.get('distinct_scripts', 0)}</div>
                    </td>
                    <td width="2%">&nbsp;</td>
                    <td width="23%" bgcolor="#f8fafc" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 14px 16px; text-align: left;">
                      <div style="font-size: 10px; font-weight: bold; text-transform: uppercase; color: #64748b; letter-spacing: 0.5px;">Items Processed</div>
                      <div style="font-size: 22px; font-weight: bold; color: #0f172a; margin-top: 4px;">{summary_stats.get('total_items', 0)}</div>
                    </td>
                    <td width="2%">&nbsp;</td>
                    <td width="26%" bgcolor="#f8fafc" style="background-color: #f8fafc; border: 2px solid #DA291C; border-radius: 6px; padding: 14px 16px; text-align: left;">
                      <div style="font-size: 10px; font-weight: bold; text-transform: uppercase; color: #64748b; letter-spacing: 0.5px;">{metric_heading}</div>
                      <div style="font-size: 22px; font-weight: bold; color: #DA291C; margin-top: 4px;">{formatted_size}</div>
                    </td>
                  </tr>
                </table>
              </td>
            </tr>

            <!-- Main Results Table (Spacious Column Proportions, 1 Row Per Script) -->
            <tr>
              <td style="padding: 16px 32px 26px;">
                <div style="font-size: 13px; font-weight: bold; text-transform: uppercase; letter-spacing: 0.5px; color: #0f172a; margin-bottom: 12px;">
                  Execution Breakdown (1 Row Per Script)
                </div>

                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border: 1px solid #cbd5e1; border-collapse: collapse; text-align: left; width: 100%;">
                  <thead>
                    <tr bgcolor="#1e293b" style="background-color: #1e293b; color: #ffffff; font-size: 11px; font-weight: bold; text-transform: uppercase; letter-spacing: 0.5px;">
                      <th width="15%" style="padding: 11px 12px; border-bottom: 2px solid #0f172a; white-space: nowrap;">Machine</th>
                      <th width="28%" style="padding: 11px 12px; border-bottom: 2px solid #0f172a;">Script Folder Name</th>
                      <th width="25%" style="padding: 11px 12px; border-bottom: 2px solid #0f172a; white-space: nowrap;">File Type</th>
                      <th width="22%" style="padding: 11px 12px; border-bottom: 2px solid #0f172a; white-space: nowrap;">Occurrences & Size</th>
                      <th width="10%" style="padding: 11px 12px; border-bottom: 2px solid #0f172a; white-space: nowrap; text-align: center;">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {''.join(table_rows_html) if table_rows_html else '<tr><td colspan="5" style="padding: 20px; text-align: center; color: #94a3b8;">No items processed.</td></tr>'}
                  </tbody>
                </table>
                {more_notice}

                <!-- Attachment Notice -->
                <table role="presentation" width="100%" cellpadding="12" cellspacing="0" border="0" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; margin-top: 22px;">
                  <tr>
                    <td style="font-size: 12px; color: #475569; line-height: 1.5;">
                      <strong style="color: #0f172a;">Attached Deliverables:</strong> The complete standalone interactive HTML tabular report is attached to this email (<code style="background-color: #e2e8f0; padding: 2px 4px; border-radius: 3px; color: #0f172a;">.html</code>). You can open it in Microsoft Edge, Chrome, or Firefox to filter, search, or print to PDF.
                    </td>
                  </tr>
                </table>
              </td>
            </tr>

            <!-- Rogers Footer Banner -->
            <tr>
              <td bgcolor="#f1f5f9" style="background-color: #f1f5f9; border-top: 3px solid #DA291C; padding: 18px 32px; text-align: center; color: #64748b; font-size: 11px;">
                <strong>Rogers Performance Engineering</strong> &bull; VuShed Multi-VM LoadRunner Optimization &bull; Automated 6:00 AM Task
              </td>
            </tr>

          </table>

          <!--[if (gte mso 9)|(IE)]>
          </td></tr></table>
          <![endif]-->

        </td>
      </tr>
    </table>
  </center>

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
