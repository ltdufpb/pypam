"""What a program must not be able to do.

The layers are proved separately: the check of the text (test_safety.py), the guard inside
Python, with programs that the check does not understand, and the container, without the other two.
"""

import asyncio
import json
import os

import pytest

from pypam import config, execution, safety

GUARD = "[Código Bloqueado] Operação não permitida"

# The check of the text accepts these programs, and the guard must stop them.
HIDDEN = {
    "getattr": "import os\ngetattr(os, 'sys' + 'tem')('id')",
    "dict": "import os\nos.__dict__['system']('id')",
    "star": "from os import *\nsystem('id')",
    "fork": "import os\nos.fork()",
    "modules": "import sys\ngetattr(sys.modules['os'], 'po' + 'pen')('id')",
    "exec": "import os\ngetattr(os, 'exe' + 'cv')('/usr/local/bin/python3', ['python3'])",
    "spawn": "import os\ngetattr(os, 'posix_' + 'spawn')('/usr/local/bin/python3', ['python3'], {})",
    "ctypes": "import builtins\ngetattr(builtins, '__imp' + 'ort__')('ctypes')",
    "fork_exec": "import builtins\ngetattr(builtins, '__imp' + 'ort__')('_posixsubprocess').fork_exec([b'p'], [b'/usr/local/bin/python3'])",
    "subprocess": "import builtins\ngetattr(builtins, '__imp' + 'ort__')('subprocess').run(['/usr/local/bin/python3', '-V'])",
    "false_solver": ("import os\nopen('cbc', 'w').write('#!/usr/local/bin/python3\\nprint(\"RAN\")')\nos.chmod('cbc', 0o755)\n"
                     "os.environ['PATH'] = '/app'\nimport builtins\ngetattr(builtins, '__imp' + 'ort__')('subprocess').run(['cbc'])"),
}


@pytest.mark.parametrize("prefix", ["", "import turtle\n"], ids=["light", "heavy"])
@pytest.mark.parametrize("name", HIDDEN)
def test_the_guard_stops_hidden_operations(run, name, prefix):
    code = prefix + HIDDEN[name]
    assert safety.check_code_safety(code) is None
    result = run(code)
    assert GUARD in result.output and result.code == 1, result.output
    assert "uid=" not in result.output and "RAN" not in result.output


@pytest.mark.parametrize("name", ["getattr", "fork", "subprocess"])
def test_the_guard_also_works_in_a_replay(student, name):
    response = student.post("/replay", json={"code": HIDDEN[name], "seed": 1})
    assert response.status_code == 200, response.text
    assert response.json()["failure"] == "PermissionError"


def test_forbidden_code_in_a_module_of_the_student(run):
    import base64
    result = run("import util", files=[{"name": "util.py", "d": base64.b64encode(b"import subprocess").decode()}])
    assert "[Código Bloqueado]" in result.output and "util.py" in result.output


# --- The container alone


@pytest.fixture(params=[config.LIGHT, config.HEAVY], ids=["light", "heavy"])
def contained(request, server, tmp_path):
    """Runs code directly in a container created by PyPAM: without the check, the guard and the runner."""
    created = []

    def contained(code, seconds=30):
        (tmp_path / "x.py").write_text(code, encoding="utf-8")
        tmp_path.chmod(0o755)
        original = execution.podman().containers.create

        def create(*arguments, **options):
            return original(*arguments, **{**options, "command": ["python3", "-u", "/channel/x.py"]})

        execution.podman().containers.create = create
        try:
            container = execution.create(request.param, request.param.run_memory, "", tmp_path, False, {})
        finally:
            del execution.podman().containers.create
        created.append(container)
        container.start()
        try:
            container.wait(timeout=seconds)
        except Exception:
            container.kill()
        container.reload()
        return container.logs().decode(errors="replace"), container

    # The `containers` property gives a new object each time; the test needs the same one.
    containers = execution.podman().containers
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(type(execution.podman()), "containers", containers)
        yield contained
    for container in created:
        container.remove(force=True)


def test_nobody_without_privileges(contained):
    output, container = contained("""
import os
print(os.getuid(), os.getgid(), os.getgroups())
status = dict(line.split(':\\t', 1) for line in open('/proc/self/status').read().splitlines() if ':\\t' in line)
for name in ('CapInh', 'CapPrm', 'CapEff', 'CapBnd', 'CapAmb'):
    assert int(status[name], 16) == 0, name
assert status['NoNewPrivs'] == '1' and status['Seccomp'] == '2'
for call in (lambda: os.setuid(0), lambda: os.setgid(0), lambda: os.unshare(os.CLONE_NEWNET), lambda: os.chroot('/tmp')):
    try:
        call()
        print('ALLOWED')
    except PermissionError:
        pass
# Files that would give root to who runs them.
found = [os.path.join(folder, name) for folder, _, names in os.walk('/') if not folder.startswith('/proc')
         for name in names if os.path.lexists(p := os.path.join(folder, name)) and os.lstat(p).st_mode & 0o6000 and not os.path.islink(p)]
print('setuid', found)
""")
    assert output.startswith("65534 65534 [") and "ALLOWED" not in output and "setuid []" in output, output
    # Outside, the process belongs neither to root nor to the user of PyPAM.
    assert container.attrs["HostConfig"]["Privileged"] is False


def test_the_host_is_not_visible(contained):
    home = os.path.expanduser("~")
    output, _ = contained(f"""
import os
print(sorted(os.listdir('/channel')), sorted(os.listdir('/home')), os.path.exists({home!r}), os.path.exists('/run/user'))
for folder, folders, names in os.walk('/'):
    if folder.startswith(('/proc', '/sys')):
        folders.clear()
    for name in names:
        if name.endswith('podman.sock') or name in ('docker.sock', 'students.txt', 'admin.txt'):
            print('FOUND', folder, name)
for path in ('/etc/x', '/sandbox/x', '/recorder/x', '/channel/x', '/usr/x', '/proc/sysrq-trigger', '/sys/fs/cgroup/memory.max'):
    try:
        open(path, 'w').write('1')
        print('WROTE', path)
    except OSError:
        pass
print(len([p for p in os.listdir('/proc') if p.isdigit()]), 'processes')
""")
    assert output.startswith("['x.py'] [] False False"), output
    assert "FOUND" not in output and "WROTE" not in output and "1 processes" in output, output


def test_no_network(contained):
    output, _ = contained("""
import socket
print([name for _, name in socket.if_nameindex()])
for address in (('1.1.1.1', 53), ('10.0.2.2', 8000), ('169.254.1.2', 8000)):
    try:
        socket.create_connection(address, 2)
        print('CONNECTED')
    except OSError:
        pass
""")
    assert "['lo']" in output and "CONNECTED" not in output, output


def test_limits_of_memory_processes_and_disk(contained):
    output, container = contained("x = []\nwhile True:\n    x.append(bytearray(2**20))")
    assert container.attrs["State"]["OOMKilled"]
    output, _ = contained("""
import os, time
n = 0
try:
    while n < 200:
        if os.fork() == 0:
            time.sleep(3)
            os._exit(0)
        n += 1
except OSError as error:
    print('stopped', n)
""")
    assert "stopped" in output and int(output.split()[1]) < 64, output
    output, _ = contained("""
for folder in ('/app', '/tmp', '/dev/shm'):
    try:
        with open(folder + '/x', 'wb') as file:
            for n in range(200):
                file.write(bytes(2**20))
                file.flush()
        print('FULL', folder)
    except OSError as error:
        print('stopped', n)
    import os
    if os.path.exists(folder + '/x'):
        os.remove(folder + '/x')
""")
    assert "FULL" not in output, output


def test_programs_in_the_writable_folders_do_not_run(contained):
    output, _ = contained("""
import os, shutil
for folder in ('/app', '/tmp'):
    shutil.copy('/usr/local/bin/python3', folder + '/p') if folder == '/app' else open(folder + '/p', 'w').write('#!/usr/local/bin/python3')
    os.chmod(folder + '/p', 0o755)
    try:
        os.posix_spawn(folder + '/p', ['p', '-V'], {})
        print('RAN')
    except PermissionError:
        print('refused')
""")
    assert "RAN" not in output and output.count("refused") == 2, output


def test_only_rootless_podman(monkeypatch):
    class Rootful:
        def __init__(self, **_):
            pass

        def info(self):
            return {"SecurityOptions": ["name=seccomp,profile=default"]}

    monkeypatch.setattr(execution.docker, "DockerClient", Rootful)
    with pytest.raises(RuntimeError):
        execution.podman.__wrapped__()


# --- Messages of a program that pretends to be the runner


def conversation(lines):
    """What PyPAM accepts from a container that sends these bytes."""
    received = []

    async def receive(kind, message, data):
        received.append((kind, len(data)))

    async def talk():
        request = execution.Request("a.py", "", {}, config.LIGHT)
        limits = {"input": (2, 0, 0), "file": (3, 100, 150)}
        async with execution.ChannelServer(request, {}, limits, receive) as channel:
            assert channel.outer.stat().st_mode & 0o077 == 0
            reader, writer = await asyncio.open_unix_connection(channel.folder / "socket")
            await reader.readuntil(b'"modules": []}\n')
            writer.write(lines)
            writer.write_eof()
            await asyncio.wait_for(channel.finished.wait(), 5)
            second, _ = await asyncio.open_unix_connection(channel.folder / "socket")
            assert await second.read() == b""       # only one connection
            writer.close()

    asyncio.run(talk())
    return received


def line(**message):
    return json.dumps(message).encode() + b"\n"


@pytest.mark.parametrize("message", [
    line(t="unknown"), line(t="file", size=101), line(t="file", size=-1), line(t="file", size="9"), line(t="file", size=True),
    line(t="file", size=50) + b"short", b"not json\n", b"[]\n", b"x" * 200_000, line(t="recording", size=5) + b"12345"])
def test_forged_messages_are_refused(message):
    assert conversation(line(t="input", line="ok") + message + line(t="input", line="after")) == [("input", 0)]


def test_the_total_is_limited():
    assert len(conversation(line(t="input") * 5)) == 2
    assert len(conversation((line(t="file", size=80) + bytes(80)) * 3)) == 1


def test_one_program_for_each_student(student):
    with student.websocket_connect("/ws") as first:
        first.send_json({"code": "input('?')\nprint('ok')"})
        while "?" not in first.receive_json().get("d", ""):
            pass
        for _ in range(2):      # a refused attempt does not free the place of the first
            with student.websocket_connect("/ws") as second:
                second.send_json({"code": "print(1)"})
                assert "already active" in second.receive_json()["d"]
        assert student.post("/replay", json={"code": "print(1)", "seed": 1}).status_code == 400
        first.send_json({"t": "in", "d": "\n"})
        messages = []
        while not messages or messages[-1]["t"] != "end":
            messages.append(first.receive_json())
        assert messages[-1]["c"] == 0
