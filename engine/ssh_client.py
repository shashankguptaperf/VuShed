"""
Paramiko SSH Client wrapper for remote VM scanning and cleaning.
Supports fast remote script execution via python/sh and SFTP fallback.
"""

import json
import time
import socket
from typing import Dict, Any, List, Optional, Tuple

PARAMIKO_ERROR = None
try:
    import paramiko
except Exception as e:
    paramiko = None
    PARAMIKO_ERROR = str(e)


class RemoteVMClient:
    """Manages SSH connections and remote execution on Virtual Machines."""

    def __init__(self, machine_config: Dict[str, Any], logger_func=None):
        self.config = machine_config
        self.host = machine_config.get('host', 'localhost')
        self.port = int(machine_config.get('port', 22))
        self.username = machine_config.get('username', '')
        self.password = machine_config.get('password', '')
        self.key_file = machine_config.get('key_file', '')
        self.log = logger_func or print
        self.client: Optional[Any] = None

    def connect(self, timeout=10) -> Tuple[bool, str]:
        """Establish SSH connection to the remote VM."""
        if not paramiko:
            msg = "Paramiko library is not installed in this Python environment. Run 'pip install paramiko'."
            if PARAMIKO_ERROR:
                msg += f" (Import error: {PARAMIKO_ERROR})"
            return False, msg

        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            connect_kwargs: Dict[str, Any] = {
                'hostname': self.host,
                'port': self.port,
                'username': self.username,
                'timeout': timeout,
                'banner_timeout': 10
            }

            if self.key_file:
                connect_kwargs['key_filename'] = self.key_file
            elif self.password:
                connect_kwargs['password'] = self.password

            self.client.connect(**connect_kwargs)
            return True, "Connected successfully"
        except socket.timeout:
            return False, f"Connection timed out to {self.host}:{self.port}"
        except paramiko.AuthenticationException:
            return False, f"Authentication failed for user {self.username}"
        except Exception as e:
            return False, f"Connection error: {str(e)}"

    def close(self):
        """Close SSH connection."""
        if self.client:
            try:
                self.client.close()
            except Exception:
                pass
            self.client = None

    def exec_command(self, cmd: str, timeout=60) -> Tuple[int, str, str]:
        """Execute command remotely and return exit code, stdout, stderr."""
        if not self.client:
            return -1, "", "Not connected"
        try:
            stdin, stdout, stderr = self.client.exec_command(cmd, timeout=timeout)
            out = stdout.read().decode('utf-8', errors='replace')
            err = stderr.read().decode('utf-8', errors='replace')
            exit_code = stdout.channel.recv_exit_status()
            return exit_code, out, err
        except Exception as e:
            return -1, "", str(e)

    def test_connection(self) -> Dict[str, Any]:
        """Test VM reachability, SSH authentication, and OS type."""
        t0 = time.time()
        ok, msg = self.connect(timeout=8)
        if not ok:
            return {
                'success': False,
                'message': msg,
                'latency_ms': round((time.time() - t0) * 1000, 1),
                'os_info': 'Unknown'
            }

        os_info = "Linux/Unix"
        code, out, _ = self.exec_command("uname -a")
        if code == 0 and out.strip():
            os_info = out.strip().split('\n')[0]
        else:
            # Check if Windows
            code, out, _ = self.exec_command("cmd.exe /c ver")
            if code == 0 and out.strip():
                os_info = f"Windows ({out.strip()})"

        latency = round((time.time() - t0) * 1000, 1)
        self.close()

        return {
            'success': True,
            'message': f"Connected successfully ({latency} ms)",
            'latency_ms': latency,
            'os_info': os_info
        }

    def run_remote_scan_clean(self, mode: str, paths: List[str]) -> Dict[str, Any]:
        """
        Execute remote scanning or cleaning on VM.
        - On Windows VDIs / hosts: uses native PowerShell via stdin (fast, no dependencies required).
        - On Linux hosts: uses Python if available.
        - Fallback: uses SFTP directory traversal.
        """
        ok, msg = self.connect()
        if not ok:
            return {'error': msg, 'scripts': []}

        # 1. Check if remote host is Windows (powershell.exe available)
        code, out, _ = self.exec_command("powershell.exe -NoProfile -Command Write-Output PS_READY")
        if code == 0 and "PS_READY" in out:
            self.log(f"[{self.config.get('name')}] Detected Windows host with PowerShell; running native PowerShell scanner")
            result = self._scan_via_remote_powershell(mode, paths)
            self.close()
            return result

        # 2. Check for remote python3 or python on Linux
        py_cmd = None
        for cand in ['python3', 'python']:
            code, _, _ = self.exec_command(f"{cand} --version")
            if code == 0:
                py_cmd = cand
                break

        if py_cmd:
            self.log(f"[{self.config.get('name')}] Detected Linux host with {py_cmd}; running remote Python scanner")
            result = self._scan_via_remote_python(py_cmd, mode, paths)
        else:
            self.log(f"[{self.config.get('name')}] Running in SFTP compatibility mode")
            result = self._scan_via_sftp(mode, paths)

        self.close()
        return result

    def _scan_via_remote_powershell(self, mode: str, paths: List[str]) -> Dict[str, Any]:
        """Execute self-contained native PowerShell scanning payload via SSH stdin."""
        paths_json = json.dumps(paths)

        ps_script = r'''
$mode = "__MODE__"
$paths = ConvertFrom-Json '__PATHS_JSON__'

$CATEGORIES = [ordered]@{
    'Result Directories'   = @('result*', 'res*')
    'Replay Logs'          = @('output.txt', 'output.bak', 'output', 'output.log')
    'Driver Logs'          = @('mdrv*.log', 'mdrv_cmd.txt', 'mdrv*', 'logfile.log', 'logfile')
    'Compiled C Artifacts' = @('pre_cci.c', 'combined_*.c', '*.ci')
    'Compiler Metadata'    = @('CompilerLogMetadata.xml', 'CompilerLogMetadata')
    'Transaction DB'       = @('TransactionsData.db', 'TransactionsData')
    'Replay Summary Reports' = @('ReplaySummaryReport.xml', 'ReplaySummaryReport')
    'UI & Editor Cache'    = @('Bookmarks.xml', 'Bookmarks', 'Breakpoints.xml', 'Breakpoints', 'UserTasks.xml', 'UserTasks', 'OutputColoringDatabase.json', 'options')
    'LRE / ALM Metadata'   = @('ScriptUploadMetadata.xml', 'ScriptUploadMetadata')
    'Scratch Index & Pickles' = @('*.pickle', '*.idx')
}

$PROTECTED_EXTS = @('.usr', '.prm', '.dat', '.cfg', '.usp', '.h', '.bak', '.dat.idx')
$PROTECTED_BASENAMES = @('custom_body_variables')

function Test-IsProtected($base) {
    if ($base -eq 'output.bak') { return $false }
    if ($PROTECTED_BASENAMES -contains $base.ToLower()) { return $true }
    $ext = [System.IO.Path]::GetExtension($base).ToLower()
    if ($PROTECTED_EXTS -contains $ext) { return $true }
    if ($base.ToLower().EndsWith('.dat.idx')) { return $true }
    if ($ext -eq '.c') {
        if ($base.ToLower() -eq 'pre_cci.c' -or $base.ToLower().StartsWith('combined_')) { return $false }
        return $true
    }
    return $false
}

function Get-JunkCategory($base) {
    if (Test-IsProtected $base) { return $null }
    foreach ($cat in $CATEGORIES.Keys) {
        if ($cat -eq 'Result Directories') { continue }
        foreach ($pat in $CATEGORIES[$cat]) {
            if ($base -like $pat) {
                if ($pat -eq '*.idx' -and $base.ToLower().EndsWith('.dat.idx')) { continue }
                return $cat
            }
        }
    }
    return $null
}

function Test-IsJunkDir($base) {
    foreach ($pat in $CATEGORIES['Result Directories']) {
        if ($base -like $pat) { return $true }
    }
    return $false
}

$systemSkipDirs = @('$recycle.bin', 'system volume information', 'windows', 'perflogs', 'programdata', '.git', 'node_modules')

$outScripts = @()
foreach ($root in $paths) {
    if (-not (Test-Path $root)) { continue }
    $allDirs = @()
    if ((Get-ChildItem -Path $root -Filter '*.usr' -File -ErrorAction SilentlyContinue).Count -gt 0) {
        $allDirs += (Get-Item $root).FullName
    }
    Get-ChildItem -Path $root -Directory -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
        $dirNameLow = $_.Name.ToLower()
        if ($systemSkipDirs -contains $dirNameLow -or $dirNameLow.StartsWith('$')) { return }
        if (-not (Test-IsJunkDir $_.Name)) {
            if ((Get-ChildItem -Path $_.FullName -Filter '*.usr' -File -ErrorAction SilentlyContinue).Count -gt 0) {
                $allDirs += $_.FullName
            }
        }
    }
    $uniqueDirs = $allDirs | Select-Object -Unique
    foreach ($sDir in $uniqueDirs) {
        $usrFiles = Get-ChildItem -Path $sDir -Filter '*.usr' -File -ErrorAction SilentlyContinue
        $sName = if ($usrFiles.Count -gt 0) { $usrFiles[0].BaseName } else { [System.IO.Path]::GetFileName($sDir) }
        $catMap = [ordered]@{}
        foreach ($k in $CATEGORIES.Keys) { $catMap[$k] = @() }
        $entries = Get-ChildItem -Path $sDir -Force -ErrorAction SilentlyContinue
        foreach ($e in $entries) {
            if ($e.PSIsContainer) {
                if (Test-IsJunkDir $e.Name) {
                    $sz = 0; $cnt = 0
                    Get-ChildItem -Path $e.FullName -File -Recurse -Force -ErrorAction SilentlyContinue | ForEach-Object { $sz += $_.Length; $cnt++ }
                    $catMap['Result Directories'] += @{ path = $e.FullName; name = $e.Name; size = $sz; is_dir = $true; file_count = $cnt }
                }
            } else {
                $cat = Get-JunkCategory $e.Name
                if ($cat) {
                    $catMap[$cat] += @{ path = $e.FullName; name = $e.Name; size = $e.Length; is_dir = $false }
                }
            }
        }

        $cleanInfo = @()
        if ($mode -eq 'clean') {
            foreach ($cat in $catMap.Keys) {
                $items = $catMap[$cat]
                if ($items.Count -eq 0) { continue }
                $clCnt = 0; $failCnt = 0; $recSz = 0; $errs = @()
                foreach ($item in $items) {
                    $p = $item.path
                    $s = [int64]$item.size
                    try {
                        if ($item.is_dir) {
                            $hasUsr = (Get-ChildItem -Path $p -Filter '*.usr' -File -Recurse -Force -ErrorAction SilentlyContinue).Count -gt 0
                            if ($hasUsr) {
                                $failCnt++; $errs += "Safety: contains .usr"; continue
                            }
                            Remove-Item -Path $p -Recurse -Force -ErrorAction Stop
                            $clCnt++; $recSz += $s
                        } else {
                            if (Test-IsProtected ([System.IO.Path]::GetFileName($p))) {
                                $failCnt++; $errs += "Protected file"; continue
                            }
                            Remove-Item -Path $p -Force -ErrorAction Stop
                            $clCnt++; $recSz += $s
                        }
                    } catch {
                        $failCnt++; $errs += $_.Exception.Message
                    }
                }
                $cleanInfo += @{ category = $cat; cleaned_count = $clCnt; failed_count = $failCnt; reclaimed_size = $recSz; errors = $errs }
            }
        }

        $outScripts += @{ script_name = $sName; script_path = $sDir; categories = $catMap; clean_info = $cleanInfo }
    }
}

$payload = @{ scripts = $outScripts } | ConvertTo-Json -Depth 6 -Compress
Write-Output ('###JSON_START###' + $payload + '###JSON_END###')
'''.replace('__MODE__', mode).replace('__PATHS_JSON__', paths_json)

        try:
            cmd = 'powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "& { [Console]::In.ReadToEnd() | Invoke-Expression }"'
            stdin, stdout, stderr = self.client.exec_command(cmd, timeout=300)
            stdin.write(ps_script)
            stdin.flush()
            stdin.channel.shutdown_write()

            out = stdout.read().decode('utf-8', errors='replace')
            err = stderr.read().decode('utf-8', errors='replace')

            if "###JSON_START###" in out and "###JSON_END###" in out:
                part = out.split("###JSON_START###")[1].split("###JSON_END###")[0]
                return json.loads(part)
            else:
                err_msg = err.strip() or out.strip() or "Empty response"
                return {'error': f"PowerShell execution failed: {err_msg}", 'scripts': []}
        except Exception as e:
            return {'error': f"PowerShell execution exception: {str(e)}", 'scripts': []}

    def _scan_via_remote_python(self, py_cmd: str, mode: str, paths: List[str]) -> Dict[str, Any]:
        """Run remote python payload via SSH to achieve maximum speed."""
        import base64

        # Standalone self-contained mini-worker script
        worker_code = """
import os, sys, fnmatch, json, shutil

CATEGORIES = {
    'Result Directories': {'type': 'dir', 'patterns': ['result*', 'res*']},
    'Replay Logs': {'type': 'file', 'patterns': ['output.txt', 'output.bak', 'output', 'output.log']},
    'Driver Logs': {'type': 'file', 'patterns': ['mdrv*.log', 'mdrv_cmd.txt', 'mdrv*', 'logfile.log', 'logfile']},
    'Compiled C Artifacts': {'type': 'file', 'patterns': ['pre_cci.c', 'combined_*.c', '*.ci']},
    'Compiler Metadata': {'type': 'file', 'patterns': ['CompilerLogMetadata.xml', 'CompilerLogMetadata']},
    'Transaction DB': {'type': 'file', 'patterns': ['TransactionsData.db', 'TransactionsData']},
    'Replay Summary Reports': {'type': 'file', 'patterns': ['ReplaySummaryReport.xml', 'ReplaySummaryReport']},
    'UI & Editor Cache': {'type': 'file', 'patterns': ['Bookmarks.xml', 'Bookmarks', 'Breakpoints.xml', 'Breakpoints', 'UserTasks.xml', 'UserTasks', 'OutputColoringDatabase.json', 'options']},
    'LRE / ALM Metadata': {'type': 'file', 'patterns': ['ScriptUploadMetadata.xml', 'ScriptUploadMetadata']},
    'Scratch Index & Pickles': {'type': 'file', 'patterns': ['*.pickle', '*.idx']}
}

PROTECTED_EXTS = {'.usr', '.prm', '.dat', '.cfg', '.usp', '.h', '.bak', '.dat.idx'}
PROTECTED_BASENAMES = {'custom_body_variables'}

def is_protected(base):
    if base == 'output.bak': return False
    if base in PROTECTED_BASENAMES: return True
    _, ext = os.path.splitext(base)
    if ext.lower() in PROTECTED_EXTS: return True
    if base.endswith('.dat.idx'): return True
    if ext.lower() == '.c':
        return not (base == 'pre_cci.c' or base.startswith('combined_'))
    return False

def classify(base):
    if is_protected(base): return None
    for cat, spec in CATEGORIES.items():
        if spec['type'] == 'file':
            for pat in spec['patterns']:
                if fnmatch.fnmatch(base.lower(), pat.lower()):
                    if pat == '*.idx' and base.endswith('.dat.idx'): continue
                    return cat
    return None

def is_junk_dir(base):
    for pat in CATEGORIES['Result Directories']['patterns']:
        if fnmatch.fnmatch(base.lower(), pat.lower()):
            return True
    return False

def run(mode, roots):
    out_scripts = []
    for root in roots:
        root = os.path.abspath(os.path.expanduser(root))
        if not os.path.exists(root):
            continue
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if not is_junk_dir(d)]
            usr_files = [f for f in fns if f.lower().endswith('.usr')]
            if not usr_files:
                continue
            script_name = os.path.splitext(usr_files[0])[0]
            cat_map = {c: [] for c in CATEGORIES}
            try:
                entries = os.listdir(dp)
            except:
                continue
            for e in entries:
                fp = os.path.join(dp, e)
                if os.path.isdir(fp):
                    if is_junk_dir(e):
                        sz, cnt = 0, 0
                        for r, _, fs in os.walk(fp):
                            for f in fs:
                                try:
                                    sz += os.path.getsize(os.path.join(r, f))
                                    cnt += 1
                                except: pass
                        cat_map['Result Directories'].append({'path': fp, 'name': e, 'size': sz, 'is_dir': True, 'file_count': cnt})
                elif os.path.isfile(fp):
                    c = classify(e)
                    if c:
                        try: sz = os.path.getsize(fp)
                        except: sz = 0
                        cat_map[c].append({'path': fp, 'name': e, 'size': sz, 'is_dir': False})
            
            clean_info = []
            if mode == 'clean':
                for cat, items in cat_map.items():
                    if not items: continue
                    cl_cnt, fail_cnt, rec_sz = 0, 0, 0
                    errs = []
                    for item in items:
                        p = item['path']
                        s = item['size']
                        try:
                            if item.get('is_dir'):
                                has_usr = False
                                for r, _, fs in os.walk(p):
                                    if any(f.lower().endswith('.usr') for f in fs):
                                        has_usr = True; break
                                if has_usr:
                                    fail_cnt += 1
                                    errs.append("Safety: contains .usr")
                                    continue
                                shutil.rmtree(p)
                                cl_cnt += 1
                                rec_sz += s
                            else:
                                if is_protected(os.path.basename(p)):
                                    fail_cnt += 1
                                    errs.append("Protected file")
                                    continue
                                os.remove(p)
                                cl_cnt += 1
                                rec_sz += s
                        except Exception as ex:
                            fail_cnt += 1
                            errs.append(str(ex))
                    clean_info.append({'category': cat, 'cleaned_count': cl_cnt, 'failed_count': fail_cnt, 'reclaimed_size': rec_sz, 'errors': errs})

            out_scripts.append({
                'script_name': script_name,
                'script_path': dp,
                'categories': cat_map,
                'clean_info': clean_info
            })
    print("###JSON_START###" + json.dumps({'scripts': out_scripts}) + "###JSON_END###")

if __name__ == '__main__':
    data = json.loads(sys.argv[1])
    run(data['mode'], data['paths'])
"""
        payload_data = json.dumps({'mode': mode, 'paths': paths})
        b64_code = base64.b64encode(worker_code.encode('utf-8')).decode('ascii')
        b64_data = base64.b64encode(payload_data.encode('utf-8')).decode('ascii')

        remote_cmd = (
            f"{py_cmd} -c \""
            f"import base64, sys; "
            f"code = base64.b64decode('{b64_code}').decode('utf-8'); "
            f"data = base64.b64decode('{b64_data}').decode('utf-8'); "
            f"sys.argv = ['worker', data]; "
            f"exec(code)"
            f"\""
        )

        code, stdout, stderr = self.exec_command(remote_cmd, timeout=300)
        if "###JSON_START###" in stdout and "###JSON_END###" in stdout:
            try:
                part = stdout.split("###JSON_START###")[1].split("###JSON_END###")[0]
                return json.loads(part)
            except Exception as e:
                return {'error': f"Failed to parse remote JSON: {e}", 'scripts': []}
        else:
            err_msg = stderr.strip() or stdout.strip() or f"Exit code {code}"
            return {'error': f"Remote execution failed: {err_msg}", 'scripts': []}

    def _scan_via_sftp(self, mode: str, paths: List[str]) -> Dict[str, Any]:
        """Fallback when Python is not available on remote host."""
        from .scanner import classify_junk_file, is_junk_dir, is_protected_file, CATEGORIES

        sftp = self.client.open_sftp()
        out_scripts = []

        def sftp_walk_usr(curr_path):
            found = []
            try:
                entries = sftp.listdir_attr(curr_path)
            except Exception:
                return []
            has_usr = False
            subdirs = []
            for attr in entries:
                if attr.filename in ('.', '..'):
                    continue
                if stat.S_ISDIR(attr.st_mode):
                    if not is_junk_dir(attr.filename):
                        subdirs.append(f"{curr_path}/{attr.filename}".replace('//', '/'))
                elif stat.S_ISREG(attr.st_mode):
                    if attr.filename.lower().endswith('.usr'):
                        has_usr = True
            if has_usr:
                found.append(curr_path)
            for sub in subdirs:
                found.extend(sftp_walk_usr(sub))
            return found

        for root in paths:
            script_dirs = sftp_walk_usr(root)
            for s_dir in script_dirs:
                try:
                    entries = sftp.listdir_attr(s_dir)
                except Exception:
                    continue
                usr_files = [e.filename for e in entries if e.filename.lower().endswith('.usr')]
                script_name = usr_files[0][:-4] if usr_files else s_dir.split('/')[-1]

                cat_map = {c: [] for c in CATEGORIES}
                for e in entries:
                    if e.filename in ('.', '..'):
                        continue
                    fp = f"{s_dir}/{e.filename}".replace('//', '/')
                    if stat.S_ISDIR(e.st_mode) and is_junk_dir(e.filename):
                        cat_map['Result Directories'].append({
                            'path': fp,
                            'name': e.filename,
                            'size': e.st_size,
                            'is_dir': True,
                            'file_count': 1
                        })
                    elif stat.S_ISREG(e.st_mode):
                        c = classify_junk_file(e.filename)
                        if c:
                            cat_map[c].append({
                                'path': fp,
                                'name': e.filename,
                                'size': e.st_size,
                                'is_dir': False
                            })

                clean_info = []
                if mode == 'clean':
                    for cat, items in cat_map.items():
                        if not items:
                            continue
                        cl_cnt, fail_cnt, rec_sz = 0, 0, 0
                        errs = []
                        for item in items:
                            try:
                                if item.get('is_dir'):
                                    self._sftp_rmtree(sftp, item['path'])
                                else:
                                    sftp.remove(item['path'])
                                cl_cnt += 1
                                rec_sz += item['size']
                            except Exception as ex:
                                fail_cnt += 1
                                errs.append(str(ex))
                        clean_info.append({
                            'category': cat,
                            'cleaned_count': cl_cnt,
                            'failed_count': fail_cnt,
                            'reclaimed_size': rec_sz,
                            'errors': errs
                        })

                out_scripts.append({
                    'script_name': script_name,
                    'script_path': s_dir,
                    'categories': cat_map,
                    'clean_info': clean_info
                })

        sftp.close()
        return {'scripts': out_scripts}

    def _sftp_rmtree(self, sftp, remote_dir):
        """Recursively delete remote directory over SFTP."""
        for item in sftp.listdir_attr(remote_dir):
            if item.filename in ('.', '..'):
                continue
            r_path = f"{remote_dir}/{item.filename}".replace('//', '/')
            if stat.S_ISDIR(item.st_mode):
                self._sftp_rmtree(sftp, r_path)
            else:
                sftp.remove(r_path)
        sftp.rmdir(remote_dir)
