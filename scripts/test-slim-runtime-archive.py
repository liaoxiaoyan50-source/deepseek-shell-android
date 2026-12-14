#!/usr/bin/env python3
import gzip
import hashlib
import io
import pathlib
import subprocess
import sys
import tarfile
import tempfile

SCRIPT = pathlib.Path(__file__).with_name("slim-runtime-archive.py")


def add_file(archive, name, payload=b"x", mode=0o644):
    info = tarfile.TarInfo(name)
    info.size = len(payload)
    info.mode = mode
    info.uid = 0
    info.gid = 0
    archive.addfile(info, io.BytesIO(payload))


def add_dir(archive, name, mode=0o755):
    info = tarfile.TarInfo(name.rstrip("/") + "/")
    info.type = tarfile.DIRTYPE
    info.mode = mode
    info.uid = 0
    info.gid = 0
    archive.addfile(info)


def add_link(archive, name, linkname, kind):
    info = tarfile.TarInfo(name)
    info.type = kind
    info.linkname = linkname
    info.uid = 0
    info.gid = 0
    info.mode = 0o777 if kind == tarfile.SYMTYPE else 0o644
    archive.addfile(info)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        archive_path = root / "debian-arm64.tar.gz"
        sha_path = root / "debian-arm64.sha256"
        with archive_path.open("wb") as raw:
            with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=9, mtime=0) as gz:
                with tarfile.open(fileobj=gz, mode="w|", format=tarfile.PAX_FORMAT) as tar:
                    add_file(tar, "usr/bin/node", b"node-binary", 0o755)
                    add_link(
                        tar,
                        "usr/bin/dsh",
                        "../lib/node_modules/@deepseek-ai/dsh/bin/dsh.js",
                        tarfile.SYMTYPE,
                    )
                    add_file(tar, "bin/sh", b"shell", 0o755)
                    add_file(tar, "etc/passwd", b"root:x:0:0:root:/root:/bin/sh\n")
                    add_link(tar, "etc/passwd-copy", "etc/passwd", tarfile.LNKTYPE)
                    add_file(tar, "usr/lib/node_modules/demo/index.js", b"console.log(1)")
                    add_file(tar, "usr/lib/node_modules/demo/index.js.map", b"map-data")
                    add_file(tar, "usr/lib/node_modules/demo/types.d.ts", b"declare const x: string")
                    add_file(tar, "usr/lib/node_modules/demo/source.ts", b"const x = 1")
                    add_file(tar, "usr/lib/node_modules/demo/README.md", b"doc")
                    add_file(tar, "usr/lib/node_modules/demo/native.pdb", b"windows symbols")
                    add_file(tar, "usr/lib/node_modules/demo/assets/office.wasm", b"wasm-data")
                    add_file(tar, "usr/bin/aarch64-linux-gnu-g++-12", b"compiler", 0o755)
                    add_dir(tar, "tmp", 0o1777)
                    add_file(tar, "tmp/scratch", b"temporary")
                    add_dir(tar, "var/log")
                    add_file(tar, "var/cache/apt/pkgcache.bin", b"apt-cache")
                    add_file(tar, "var/lib/apt/lists/debian_Packages", b"apt-lists")
                    add_file(tar, "var/log/app.log", b"log")
                    add_file(tar, "root/.npm/_cacache/data", b"npm-cache")
                    add_file(tar, "usr/share/doc/pkg/copyright", b"copyright")
        sha_path.write_text("old digest\n", encoding="ascii")

        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(archive_path), str(sha_path)],
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            raise SystemExit(f"prune command failed: {result.stderr}")

        with tarfile.open(archive_path, "r:gz") as tar:
            members = {member.name: member for member in tar.getmembers()}
            names = set(members)
            required = ("usr/bin/node", "usr/bin/dsh", "bin/sh", "etc/passwd")
            for entry in required:
                assert entry in names, f"required runtime entry missing: {entry}"

            assert members["usr/bin/dsh"].issym(), "dsh symlink type changed"
            assert (
                members["usr/bin/dsh"].linkname
                == "../lib/node_modules/@deepseek-ai/dsh/bin/dsh.js"
            ), "dsh symlink target changed"
            assert members["etc/passwd-copy"].islnk(), "hard-link type changed"
            assert members["etc/passwd-copy"].linkname == "etc/passwd", "hard-link target changed"
            assert members["etc/passwd"].uid == 0, "root ownership changed"
            assert members["tmp"].isdir() and members["tmp"].mode == 0o1777, "/tmp directory or sticky bit removed"
            assert "tmp/scratch" not in names, "temporary contents retained"
            assert members["var/log"].isdir(), "/var/log directory removed"
            assert members["usr/bin/node"].mode == 0o755, "executable mode changed"

            keep_entries = (
                "usr/lib/node_modules/demo/index.js",
                "usr/lib/node_modules/demo/assets/office.wasm",
                "usr/bin/aarch64-linux-gnu-g++-12",
            )
            for entry in keep_entries:
                assert entry in names, f"functional runtime entry removed: {entry}"

            remove_entries = (
                "usr/lib/node_modules/demo/index.js.map",
                "usr/lib/node_modules/demo/types.d.ts",
                "usr/lib/node_modules/demo/source.ts",
                "usr/lib/node_modules/demo/README.md",
                "usr/lib/node_modules/demo/native.pdb",
                "var/cache/apt/pkgcache.bin",
                "var/lib/apt/lists/debian_Packages",
                "var/log/app.log",
                "root/.npm/_cacache/data",
                "usr/share/doc/pkg/copyright",
            )
            for entry in remove_entries:
                assert entry not in names, f"build residue retained: {entry}"

        expected = hashlib.sha256(archive_path.read_bytes()).hexdigest()
        assert sha_path.read_text(encoding="ascii").strip() == expected, "SHA-256 sidecar not refreshed"
        print(result.stdout.strip())
        print("slim runtime archive tests passed")


if __name__ == "__main__":
    main()
