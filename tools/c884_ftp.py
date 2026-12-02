#!/usr/bin/env python3
"""Read-only access to a C-884's anonymous FTP area.

The controller's embedded Linux runs an FTP server that accepts anonymous
logins and exposes:
  /C884/parameter/   stored axis parameters (parameter.ini) and related files
  /C884/macros/      stored GCS macros
  /piuser/python/    the on-board copy of PIPython and its samples
  /PIHexapodFWUpdate/  firmware update drop directory (left alone here)

HOST may be an IPv4 address or an IPv6 link-local address with its interface,
e.g. fe80::821f:12ff:fe6f:8741%enp4s0f0 (see lan_find.py). The controller has
no real-time clock, so file times count from 1970-01-01 at each power-on.

usage:
  c884_ftp.py HOST ls [PATH ...]      list directories, two levels deep
  c884_ftp.py HOST get REMOTE OUTDIR  download one file
  c884_ftp.py HOST backup OUTDIR      download /C884/parameter and /C884/macros
"""
import ftplib
import pathlib
import sys


class ScopedFTP(ftplib.FTP):
    """ftplib drops the %interface scope from the EPSV data address; restore it."""

    def makepasv(self):
        _, port = super().makepasv()
        return self.host, port


def connect(host):
    ftp = ScopedFTP(timeout=10)
    ftp.connect(host, 21)
    ftp.login()  # anonymous
    return ftp


def listing(ftp, path):
    """[(name, is_dir, raw_line)] for path, without '.' and '..'."""
    lines = []
    ftp.retrlines(f"LIST -la {path}", lines.append)
    entries = []
    for line in lines:
        parts = line.split(None, 8)
        if len(parts) == 9 and parts[8] not in (".", ".."):
            entries.append((parts[8], line.startswith("d"), line))
    return entries


def show(ftp, path, depth=0, maxdepth=2):
    indent = "  " * depth
    try:
        entries = listing(ftp, path)
    except ftplib.all_errors as e:
        print(f"{indent}[{path}] {e}")
        return
    print(f"{indent}[{path}]")
    for _, _, line in entries:
        print(f"{indent}  {line}")
    if depth < maxdepth:
        for name, is_dir, _ in entries:
            if is_dir:
                show(ftp, path.rstrip("/") + "/" + name, depth + 1, maxdepth)


def download(ftp, remote, outdir):
    outdir = pathlib.Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    local = outdir / pathlib.PurePosixPath(remote).name
    with open(local, "wb") as f:
        ftp.retrbinary(f"RETR {remote}", f.write)
    stamp = ftp.sendcmd(f"MDTM {remote}").split()[-1]
    print(f"{remote}  {local.stat().st_size} bytes  controller mtime {stamp}")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    host, command, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    ftp = connect(host)
    try:
        if command == "ls":
            for path in args or ["/"]:
                show(ftp, path)
        elif command == "get" and len(args) == 2:
            download(ftp, args[0], args[1])
        elif command == "backup" and len(args) == 1:
            for sub in ("parameter", "macros"):
                for name, is_dir, _ in listing(ftp, f"/C884/{sub}"):
                    if not is_dir:
                        download(ftp, f"/C884/{sub}/{name}", pathlib.Path(args[0]) / sub)
        else:
            sys.exit(__doc__)
    finally:
        try:
            ftp.quit()
        except ftplib.all_errors:
            pass


if __name__ == "__main__":
    main()
