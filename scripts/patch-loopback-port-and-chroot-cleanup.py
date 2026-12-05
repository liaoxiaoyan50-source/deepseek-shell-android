#!/usr/bin/env python3
"""Allocate a free loopback port per DSH process and clean CHROOT children on exit."""
from pathlib import Path
import sys

if len(sys.argv) != 4:
    raise SystemExit(
        "usage: patch-loopback-port-and-chroot-cleanup.py "
        "<ContainerCommandBuilder.kt> <ProotProcessLauncher.kt> <ContainerCommandBuilderTest.kt>"
    )

builder_path, launcher_path, test_path = map(Path, sys.argv[1:])
builder = builder_path.read_text(encoding="utf-8")
launcher = launcher_path.read_text(encoding="utf-8")
tests = test_path.read_text(encoding="utf-8")


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one source match, found {count}")
    return source.replace(old, new, 1)


builder = replace_once(
    builder,
    "package io.github.deepseekshell.core\n",
    "package io.github.deepseekshell.core\n\n"
    "import java.net.InetAddress\n"
    "import java.net.ServerSocket\n",
    "loopback port imports",
)
builder = replace_once(
    builder,
    "    val dshHome: String,\n)",
    "    val dshHome: String,\n"
    "    val webPort: Int = 3080,\n)",
    "ContainerPaths webPort",
)
builder = replace_once(
    builder,
    ")\n\nobject ContainerCommandBuilder {",
    """)\n\n/** Picks a free loopback port for each DSH process. */
object LoopbackPortAllocator {
    fun allocate(): Int =
        ServerSocket(0, 1, InetAddress.getByName("127.0.0.1")).use { it.localPort }
}

object ContainerCommandBuilder {""",
    "loopback port allocator",
)
builder = replace_once(
    builder,
    '            "3080",\n',
    '            paths.webPort.toString(),\n',
    "PRoot dynamic port",
)

old_cleanup = r'''            append("DSH_HOME=${quote(paths.dshHome)}; ")
            append("cleanup() { ")
            append("umount \"\\$ROOT/root/.dsh\" 2>/dev/null || true; ")'''
new_cleanup = r'''            append("DSH_HOME=${quote(paths.dshHome)}; ")
            append("DSH_PID=; ")
            append("cleanup() { ")
            append("if [ -n \"\\$DSH_PID\" ]; then kill -TERM \"\\$DSH_PID\" 2>/dev/null || true; wait \"\\$DSH_PID\" 2>/dev/null || true; fi; ")
            append("umount \"\\$ROOT/root/.dsh\" 2>/dev/null || true; ")'''
# Construct the exact Kotlin source lines without relying on shell interpolation.
old_cleanup = '            append("DSH_HOME=${quote(paths.dshHome)}; ")\n' + \
    '            append("cleanup() { ")\n' + \
    '            append("umount \\"\\$ROOT/root/.dsh\\" 2>/dev/null || true; ")'
new_cleanup = '            append("DSH_HOME=${quote(paths.dshHome)}; ")\n' + \
    '            append("DSH_PID=; ")\n' + \
    '            append("cleanup() { ")\n' + \
    '            append("if [ -n \\"\\$DSH_PID\\" ]; then kill -TERM \\"\\$DSH_PID\\" 2>/dev/null || true; wait \\"\\$DSH_PID\\" 2>/dev/null || true; fi; ")\n' + \
    '            append("umount \\"\\$ROOT/root/.dsh\\" 2>/dev/null || true; ")'
builder = replace_once(builder, old_cleanup, new_cleanup, "CHROOT child cleanup")

builder = replace_once(
    builder,
    '            append("}; trap cleanup EXIT; ")',
    '            append("}; trap cleanup EXIT; trap \'exit 143\' HUP INT TERM; ")',
    "CHROOT signal cleanup",
)
old_command = (
    '            append("PATH=${quote(CONTAINER_PATH)} /usr/bin/dsh --profile web --no-open ")\n'
    '            append("--host 127.0.0.1 --port 3080")'
)
new_command = (
    '            append("PATH=${quote(CONTAINER_PATH)} TMPDIR=/tmp LANG=C.UTF-8 /usr/bin/dsh --profile web --no-open ")\n'
    '            append("--host 127.0.0.1 --port ${paths.webPort} & DSH_PID=\\$!; wait \\$DSH_PID")'
)
builder = replace_once(builder, old_command, new_command, "CHROOT dynamic port and waited child")

launcher = replace_once(
    launcher,
    "import java.io.IOException\n",
    "import java.io.IOException\n"
    "import io.github.deepseekshell.core.LoopbackPortAllocator\n",
    "launcher allocator import",
)
launcher_old = "            dshHome = dshHome.absolutePath," + chr(10) + "        )"
launcher_new = (
    "            dshHome = dshHome.absolutePath,"
    + chr(10)
    + "            webPort = LoopbackPortAllocator.allocate(),"
    + chr(10)
    + "        )"
)
launcher_matches = launcher.count(launcher_old)
if launcher_matches != 2:
    raise SystemExit(f"Expected two launcher constructor sites, found {launcher_matches}")
launcher = launcher.replace(launcher_old, launcher_new)
print(f"Patched launcher port allocations: {launcher.count('LoopbackPortAllocator.allocate()')}")


tests = replace_once(
    tests,
    "        dshHome = \"/data/user/0/app/files/dsh-home\",\n",
    "        dshHome = \"/data/user/0/app/files/dsh-home\",\n"
    "        webPort = 43123,\n",
    "test port fixture",
)
tests = replace_once(
    tests,
    '        assertTrue(command.contains("3080"))\n',
    '        val portIndex = command.indexOf("--port")\n'
    '        assertTrue(portIndex >= 0)\n'
    '        assertEquals(paths.webPort.toString(), command[portIndex + 1])\n',
    "PRoot selected port assertion",
)
tests = replace_once(
    tests,
    '        assertTrue(command[2].contains("trap cleanup EXIT"))\n',
    '        assertTrue(command[2].contains("trap cleanup EXIT"))\n'
    '        assertTrue(command[2].contains("trap \'exit 143\' HUP INT TERM"))\n'
    '        assertTrue(command[2].contains("--port ${paths.webPort}"))\n'
    '        assertTrue(command[2].contains("DSH_PID"))\n',
    "CHROOT cleanup and port assertions",
)
tests = replace_once(
    tests,
    '    @Test\n    fun `chroot path shell-quotes paths containing spaces`() {',
    '    @Test\n'
    '    fun `loopback allocator returns a currently bindable port`() {\n'
    '        val port = LoopbackPortAllocator.allocate()\n'
    '        java.net.ServerSocket(port).use { socket -> assertEquals(port, socket.localPort) }\n'
    '    }\n\n'
    '    @Test\n    fun `chroot path shell-quotes paths containing spaces`() {',
    "loopback allocator unit test",
)

builder_path.write_text(builder, encoding="utf-8")
launcher_path.write_text(launcher, encoding="utf-8")
test_path.write_text(tests, encoding="utf-8")
print("Applied dynamic loopback port allocation and CHROOT child cleanup")
