"""Opt-in Windows release updater. Never writes user settings."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import zipfile

REPO = 'mcd573/vatsim-stream-companion'
EXE = 'VATSIM Stream Companion.exe'
ZIP = 'VATSIM-Stream-Companion-Windows.zip'
FILES = [EXE, 'version.json', 'README.md'] + ['web/'+n for n in (
    'dashboard.html','header.html','vertical.html','traffic.html','overlay.html',
    'control.html','appearance.js','appearance-ui.js')]
VERSION = '4.3.1'

def version_tuple(value):
    if not re.fullmatch(r'v?\d+\.\d+\.\d+', value):
        raise ValueError('Invalid stable version')
    return tuple(map(int,value.lstrip('v').split('.')))

def request(url, limit, accept='application/octet-stream'):
    req=urllib.request.Request(url,headers={'User-Agent':'VATSIM-Stream-Companion','Accept':accept})
    with urllib.request.urlopen(req,timeout=30) as response:
        data=response.read(limit+1)
    if len(data)>limit:raise ValueError('Download exceeds size limit')
    return data

def message(text, flags=0):
    return ctypes.windll.user32.MessageBoxW(None,text,'VATSIM Stream Companion',flags|0x40000)

# Static helper, invoked without shell interpolation. Wait for the original
# process, back up managed files, replace them, and restore on copy failure.
HELPER = r'''
param([string]$Install,[string]$Stage,[int]$OldPid)
$ErrorActionPreference = 'Stop'
$files = @('VATSIM Stream Companion.exe','version.json','README.md','web/dashboard.html','web/header.html','web/vertical.html','web/traffic.html','web/overlay.html','web/control.html','web/appearance.js','web/appearance-ui.js')
$backup = Join-Path $Stage 'backup'
$changed = @()
try {
    $p = Get-Process -Id $OldPid -ErrorAction SilentlyContinue
    if ($p -and !$p.WaitForExit(60000)) { throw 'Companion did not exit' }
    foreach ($f in $files) {
        $dst = Join-Path $Install $f
        $src = Join-Path (Join-Path $Stage 'new') $f
        $bak = Join-Path $backup $f
        if (!(Test-Path -LiteralPath $src -PathType Leaf)) { throw "Missing $f" }
        if (Test-Path -LiteralPath $dst) {
            New-Item -ItemType Directory -Force -Path (Split-Path $bak) | Out-Null
            Copy-Item -LiteralPath $dst -Destination $bak
        }
        $changed += $f
        Copy-Item -LiteralPath $src -Destination $dst -Force
    }
    Start-Process -FilePath (Join-Path $Install 'VATSIM Stream Companion.exe') -WorkingDirectory $Install
} catch {
    $failure = $_.Exception.Message
    foreach ($f in $changed) {
        try {
            $dst = Join-Path $Install $f
            $bak = Join-Path $backup $f
            if (Test-Path -LiteralPath $bak) { Copy-Item -LiteralPath $bak -Destination $dst -Force }
            elseif (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Force }
        } catch { $failure += "; rollback: " + $_.Exception.Message }
    }
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show("Update failed: $failure. Backup location: $backup",'VATSIM Stream Companion') | Out-Null
}
'''

class Updater:
    def __init__(self, base, quit_app):
        self.base=Path(base)
        self.quit_app=quit_app
        self.lock=threading.Lock()
        self.available=None
        self.status='Not checked'
    def check(self, manual=False):
        if not self.lock.acquire(False):return
        try:
            self.status='Checking for updates'
            data=json.loads(request('https://api.github.com/repos/'+REPO+'/releases/latest',2_000_000,'application/vnd.github+json'))
            tag=data['tag_name']
            if data.get('draft') or data.get('prerelease') or version_tuple(tag)<=version_tuple(VERSION):
                self.available=None
                self.status='Up to date'
                if manual:message('You are running the latest stable version.')
                return
            assets={a['name']:a for a in data['assets']}
            if not all(n in assets for n in (ZIP,'SHA256SUMS.txt')):
                raise ValueError('Release files are not yet available')
            previous=self.available
            self.available=tag
            self.status='Update available: '+tag
            if not manual and previous==tag:return
            if not getattr(sys,'frozen',False):
                if manual:message('Update '+tag+' is available. Install the packaged Windows application to enable automatic installation.')
                return
            notes=str(data.get('body') or '')[:1600]
            if message('Update '+tag+' is available.\n\n'+notes+'\n\nDownload and install now? The companion will restart and OBS overlays will briefly disconnect.',0x24)!=6:return
            self.status='Downloading update'
            prefix='https://github.com/'+REPO+'/releases/download/'+tag+'/'
            checksum=request(prefix+'SHA256SUMS.txt',8192).decode('utf-8-sig')
            match=re.fullmatch(r'([0-9a-fA-F]{64})\s+\*?'+re.escape(ZIP)+r'\s*',checksum.strip())
            if not match:raise ValueError('Invalid checksum file')
            payload=request(prefix+ZIP,300_000_000)
            if hashlib.sha256(payload).hexdigest()!=match[1].lower():raise ValueError('Checksum mismatch')
            stage=Path(tempfile.mkdtemp(prefix='VATSIM-update-'))
            try:
                archive=stage/'update.zip'
                archive.write_bytes(payload)
                with zipfile.ZipFile(archive) as z:
                    names=[i.filename for i in z.infolist() if not i.is_dir()]
                    if len(names)!=len(set(names)) or set(names)!=set(FILES):raise ValueError('Unexpected archive contents')
                    if sum(i.file_size for i in z.infolist())>400_000_000:raise ValueError('Archive too large')
                    for name in FILES:
                        target=stage/'new'/name
                        target.parent.mkdir(parents=True,exist_ok=True)
                        with z.open(name) as src,target.open('wb') as dst:shutil.copyfileobj(src,dst)
                if version_tuple(json.loads((stage/'new/version.json').read_text())['version'])!=version_tuple(tag):raise ValueError('Package version mismatch')
                if Path(sys.executable).resolve()!=self.base/EXE:raise ValueError('Unexpected executable name')
                helper=stage/'install.ps1'
                helper.write_text(HELPER,encoding='utf-8-sig')
                powershell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
                subprocess.Popen([str(powershell),'-NoProfile','-NonInteractive','-File',str(helper),'-Install',str(self.base),'-Stage',str(stage),'-OldPid',str(os.getpid())],creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception:
                shutil.rmtree(stage,ignore_errors=True)
                raise
            self.status='Installing update'
            self.quit_app()
        except Exception as exc:
            self.status='Update check failed: '+str(exc)
            if manual or self.available:message(self.status,0x10)
        finally:
            self.lock.release()
    def loop(self, stop):
        if stop.wait(10):return
        while not stop.is_set():
            self.check()
            if stop.wait(21600):return
