"""
Reporter module for generating execution logs and tabular HTML reports with Rogers branding.

Required Table Columns:
Machine | Script Folder Name | Folder Path | File Type | Occurances | Status
"""

import os
import time
from datetime import datetime
from typing import List, Dict, Any, Union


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


class ExecutionReporter:
    """Generates text logs and Rogers-branded HTML tabular reports for LoadRunner cleanup/scan tasks."""

    def __init__(self, task_id: str, mode: str, base_dir: str):
        self.task_id = task_id
        self.mode = mode  # 'scan' or 'clean'
        self.mode_label = "Redundant Files Check (Audit Mode)" if mode == 'scan' else "Clean & Purge Mode"
        self.base_dir = base_dir
        self.reports_dir = os.path.join(base_dir, 'reports')
        self.logs_dir = os.path.join(base_dir, 'logs')
        os.makedirs(self.reports_dir, exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)

        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_filename = f"cleanup_{mode}_{timestamp_str}.log"
        self.html_filename = f"report_{mode}_{timestamp_str}.html"
        self.log_path = os.path.join(self.logs_dir, self.log_filename)
        self.html_path = os.path.join(self.reports_dir, self.html_filename)

        self.log_entries: List[str] = []
        self.rows: List[Dict[str, Any]] = []
        self.start_time = time.time()

        self.append_log(f"=== VuShed: Multi-VM LoadRunner {self.mode_label} Started ===")
        self.append_log(f"Task ID: {self.task_id}")
        self.append_log(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    def append_log(self, message: str):
        """Append a message to the in-memory log and write to file."""
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] {message}"
        self.log_entries.append(line)
        try:
            with open(self.log_path, 'a', encoding='utf-8') as f:
                f.write(line + "\n")
        except Exception:
            pass

    def add_table_row(self, machine: str, script_name: str, folder_path: str,
                      file_type: Union[str, List[str]], occurrences: Union[str, List[str]], status: str,
                      total_summary: str = "", raw_size: int = 0, raw_count: int = 0, status_type: str = "info"):
        """Add one single row per script folder, aggregating all redundant file types in subsequent cells."""
        # Format File Type column
        if isinstance(file_type, list):
            ft_raw = file_type
            if file_type:
                ft_html = '<div class="space-y-1">' + ''.join(
                    f'<div class="flex items-center gap-1.5"><span class="w-1.5 h-1.5 rounded-full bg-red-600 inline-block shrink-0"></span><span>{item}</span></div>'
                    for item in file_type
                ) + '</div>'
            else:
                ft_html = '<span class="text-emerald-600 font-semibold">None (All Clean)</span>'
        else:
            ft_raw = [str(file_type)]
            ft_html = str(file_type)

        # Format Occurrences column
        if isinstance(occurrences, list):
            occ_raw = occurrences
            if occurrences:
                occ_lines = [f'<div class="text-slate-700 dark:text-slate-300">{item}</div>' for item in occurrences]
                if total_summary:
                    occ_lines.append(f'<div class="font-bold text-xs pt-1 mt-1 border-t border-slate-200 dark:border-slate-700 text-[#DA291C]">{total_summary}</div>')
                occ_html = '<div class="space-y-1">' + ''.join(occ_lines) + '</div>'
            else:
                occ_html = '0 files (0 B)'
        else:
            occ_raw = [str(occurrences)]
            occ_html = str(occurrences)

        self.rows.append({
            'machine': machine,
            'script_name': script_name,
            'folder_path': folder_path,
            'file_type': ft_html,
            'file_type_raw': ft_raw,
            'occurrences': occ_html,
            'occurrences_raw': occ_raw,
            'total_summary': total_summary,
            'status': status,
            'status_type': status_type,
            'raw_size': raw_size,
            'raw_count': raw_count
        })

    def generate_html_report(self) -> str:
        """Render the standalone HTML report with Rogers corporate branding."""
        duration_sec = round(time.time() - self.start_time, 2)
        total_rows = len(self.rows)

        # Statistics
        distinct_machines = len(set(r['machine'] for r in self.rows)) if self.rows else 0
        distinct_scripts = len(set((r['machine'], r['folder_path']) for r in self.rows)) if self.rows else 0
        total_redundant_size = sum(r.get('raw_size', 0) for r in self.rows)
        total_occurrences_count = sum(r.get('raw_count', 0) for r in self.rows)

        badge_class_map = {
            'clean': 'bg-emerald-100 text-emerald-800 border-emerald-300',
            'cleaned': 'bg-teal-100 text-teal-800 border-teal-300',
            'warning': 'bg-amber-100 text-amber-800 border-amber-300',
            'danger': 'bg-rose-100 text-rose-800 border-rose-300',
            'info': 'bg-slate-100 text-slate-800 border-slate-300'
        }

        # Build table rows HTML (1 row per script)
        rows_html = []
        for i, row in enumerate(self.rows, start=1):
            st_type = row.get('status_type', 'info')
            badge_cls = badge_class_map.get(st_type, badge_class_map['info'])

            rows_html.append(f"""
            <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors border-b border-slate-200 dark:border-slate-800">
              <td class="py-3.5 px-4 font-semibold text-slate-900 dark:text-slate-100 align-top whitespace-nowrap">
                <span class="inline-flex items-center gap-1.5">
                  <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><rect width="20" height="14" x="2" y="3" rx="2"/><line x1="8" x2="16" y1="21" y2="21"/><line x1="12" x2="12" y1="17" y2="21"/></svg>
                  {row['machine']}
                </span>
              </td>
              <td class="py-3.5 px-4 font-mono text-sm text-[#DA291C] font-bold align-top">
                {row['script_name']}
              </td>
              <td class="py-3.5 px-4 font-mono text-xs text-slate-500 dark:text-slate-400 break-all max-w-sm align-top">
                {row['folder_path']}
              </td>
              <td class="py-3.5 px-4 text-sm font-medium text-slate-800 dark:text-slate-200 align-top">
                {row['file_type']}
              </td>
              <td class="py-3.5 px-4 text-sm align-top">
                {row['occurrences']}
              </td>
              <td class="py-3.5 px-4 whitespace-nowrap align-top">
                <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border {badge_cls}">
                  {row['status']}
                </span>
              </td>
            </tr>
            """)

        table_body_content = "".join(rows_html) if rows_html else """
        <tr>
          <td colspan="6" class="py-8 text-center text-slate-400">No script folders scanned or match the criteria.</td>
        </tr>
        """

        metric_label = "Disk Space Reclaimed" if self.mode == 'clean' else "Redundant Space Found"

        html_template = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>VuShed Report - {self.mode_label}</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    @media print {{
      .no-print {{ display: none !important; }}
      body {{ background: white !important; color: black !important; }}
    }}
  </style>
</head>
<body class="bg-slate-100 dark:bg-slate-900 text-slate-800 dark:text-slate-100 min-h-screen p-4 sm:p-8 font-sans">
  <div class="max-w-7xl mx-auto space-y-6">
    
    <!-- Top Action Bar -->
    <div class="flex flex-wrap items-center justify-between gap-4 no-print">
      <a href="/" class="inline-flex items-center gap-2 px-4 py-2 bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 rounded-lg text-sm font-medium transition">
        &larr; Back to VuShed Dashboard
      </a>
      <div class="flex items-center gap-2">
        <button onclick="window.print()" class="inline-flex items-center gap-1.5 px-4 py-2 bg-[#DA291C] hover:bg-red-700 text-white rounded-lg text-sm font-semibold shadow-md transition">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4a2 2 0 00-2-2H9a2 2 0 00-2 2v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z"></path></svg>
          Print / Save PDF
        </button>
      </div>
    </div>

    <!-- Rogers Corporate Header Card -->
    <div class="bg-[#DA291C] text-white rounded-2xl p-6 sm:p-8 shadow-xl border border-red-700">
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div class="flex items-center gap-3">
            <span class="px-3 py-1 rounded-md text-xs font-bold uppercase tracking-wider bg-black/30 text-white border border-white/20">
              ROGERS PERFORMANCE ENGINEERING &bull; VUSHED
            </span>
            <span class="text-xs text-red-100 font-mono">TASK ID: {self.task_id}</span>
          </div>
          <h1 class="text-2xl sm:text-3xl font-extrabold tracking-tight mt-2 text-white">
            LoadRunner Scripts Redundant Files Report
          </h1>
          <p class="text-red-100 text-sm mt-1">
            Mode: <strong class="text-white font-bold">{self.mode_label}</strong> &bull; Generated: {datetime.now().strftime('%b %d, %Y %I:%M:%S %p')}
          </p>
        </div>
        <div class="text-right border-t md:border-t-0 md:border-l border-white/20 pt-4 md:pt-0 md:pl-6">
          <div class="text-xs text-red-100 uppercase tracking-wide font-semibold">Execution Time</div>
          <div class="text-2xl font-bold font-mono text-white">{duration_sec}s</div>
        </div>
      </div>

      <!-- Metric Cards Grid -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-4 mt-6 pt-6 border-t border-white/20">
        <div class="bg-white rounded-xl p-4 shadow-sm text-slate-800">
          <div class="text-xs font-bold uppercase tracking-wider text-slate-500">Target Machines</div>
          <div class="text-2xl font-black text-slate-900 mt-1">{distinct_machines}</div>
        </div>
        <div class="bg-white rounded-xl p-4 shadow-sm text-slate-800">
          <div class="text-xs font-bold uppercase tracking-wider text-slate-500">VuGen Scripts</div>
          <div class="text-2xl font-black text-slate-900 mt-1">{distinct_scripts}</div>
        </div>
        <div class="bg-white rounded-xl p-4 shadow-sm text-slate-800">
          <div class="text-xs font-bold uppercase tracking-wider text-slate-500">Items Processed</div>
          <div class="text-2xl font-black text-slate-900 mt-1">{total_occurrences_count}</div>
        </div>
        <div class="bg-white rounded-xl p-4 shadow-sm text-slate-800 border-2 border-red-500">
          <div class="text-xs font-bold uppercase tracking-wider text-slate-500">{metric_label}</div>
          <div class="text-2xl font-black text-[#DA291C] mt-1">
            {human_size(total_redundant_size)}
          </div>
        </div>
      </div>
    </div>

    <!-- Search / Filter Bar -->
    <div class="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-200 dark:border-slate-700 flex flex-wrap items-center justify-between gap-4 no-print">
      <div class="relative flex-1 min-w-[280px]">
        <input type="text" id="searchInput" onkeyup="filterTable()" placeholder="Filter by machine, script name, or file type..." class="w-full pl-10 pr-4 py-2 text-sm bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-red-500">
        <svg class="w-4 h-4 text-slate-400 absolute left-3 top-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" x2="16.65" y1="21" y2="16.65"/></svg>
      </div>
      <div class="text-xs text-slate-500 dark:text-slate-400">
        Showing <span id="visibleCount" class="font-bold text-slate-800 dark:text-slate-200">{total_rows}</span> script(s)
      </div>
    </div>

    <!-- 1 Cell Per Script Tabular Format Report -->
    <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
      <div class="overflow-x-auto">
        <table id="reportTable" class="w-full text-left border-collapse">
          <thead>
            <tr class="bg-slate-900 text-white text-xs font-bold uppercase tracking-wider">
              <th class="py-3.5 px-4">Machine</th>
              <th class="py-3.5 px-4">Script Folder Name</th>
              <th class="py-3.5 px-4">Folder Path</th>
              <th class="py-3.5 px-4">File Type</th>
              <th class="py-3.5 px-4">Occurrences & Size</th>
              <th class="py-3.5 px-4">Status</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
            {table_body_content}
          </tbody>
        </table>
      </div>
    </div>

    <!-- Associated Execution Log Excerpt -->
    <div class="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 p-6">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-sm font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300 flex items-center gap-2">
          <svg class="w-4 h-4 text-[#DA291C]" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h7"/></svg>
          Execution Log ({self.log_filename})
        </h2>
        <a href="/logs/{self.log_filename}" target="_blank" class="text-xs text-[#DA291C] hover:underline font-semibold">
          Open Raw Log File &rarr;
        </a>
      </div>
      <pre class="bg-slate-950 text-slate-300 p-4 rounded-xl text-xs font-mono overflow-x-auto max-h-72 leading-relaxed">{''.join(line + "\\n" for line in self.log_entries)}</pre>
    </div>

    <!-- Rogers Footer -->
    <div class="text-center text-xs text-slate-400 py-4 border-t border-slate-200 dark:border-slate-800">
      Rogers Performance Engineering &bull; VuShed Automated Multi-VM Storage Optimization
    </div>

  </div>

  <script>
    function filterTable() {{
      const filter = document.getElementById('searchInput').value.toLowerCase();
      const rows = document.querySelectorAll('#reportTable tbody tr');
      let count = 0;
      rows.forEach(row => {{
        const text = row.textContent.toLowerCase();
        if (text.includes(filter)) {{
          row.style.display = '';
          count++;
        }} else {{
          row.style.display = 'none';
        }}
      }});
      document.getElementById('visibleCount').textContent = count;
    }}
  </script>
</body>
</html>
"""

        with open(self.html_path, 'w', encoding='utf-8') as f:
            f.write(html_template)

        self.append_log(f"Report generated: {self.html_filename}")
        self.append_log(f"Completed in {duration_sec}s")
        return self.html_filename
