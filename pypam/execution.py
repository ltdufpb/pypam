"""Runs a student's program, or records it for the replay, in a container of its own.

The containers belong to the rootless Podman of the user that runs PyPAM, reached through its
socket. Podman offers there the same API of Docker, so the client is Docker's Python library:
Podman's own library cannot connect to the terminal of a container.

Each container has two connections with PyPAM: the terminal, and a Unix socket for what the
terminal does not show (sandbox/channel.py). Whatever comes from the container is under the
control of the student's program. So it is limited, checked and sent only to that student.
"""

import asyncio
import base64
import binascii
import codecs
import json
import logging
import os
import re
import secrets
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import cache, partial
from pathlib import Path

import docker
from fastapi import WebSocketDisconnect
from python_program_visualizer import RECORDER

from . import config, safety

logger = logging.getLogger("pypam")
# Another PyPAM of the same user, such as one being tested, has other containers.
LABEL = {"pypam": str(config.DATA)}
# Waiting for a container and reading its terminal block a thread each.
threads = ThreadPoolExecutor(max_workers=4 * config.MAX_CONCURRENT_USERS + 4, thread_name_prefix="podman")

slots = asyncio.Semaphore(config.MAX_CONCURRENT_USERS)
active_users = set()

NOT_BUILT = "[Indisponível] Os pacotes deste programa ainda não foram instalados no servidor."


class Refused(Exception):
    """A request that is not going to run. The message is for the student."""


# --- PODMAN ---


@cache
def podman():
    client = docker.DockerClient(base_url=f"unix://{config.PODMAN_SOCKET}", timeout=60)
    if not any("rootless" in option for option in client.info().get("SecurityOptions") or []):
        raise RuntimeError("PyPAM only runs programs with a rootless Podman")
    return client


def prepare():
    """Checks Podman and removes containers left by a previous interruption."""
    client = podman()
    client.images.get(config.LIGHT.name)
    for script in (config.SANDBOX / "run-program.py", RECORDER):
        if not script.stat().st_mode & 0o004:
            raise RuntimeError(f"The containers cannot read {script}. Run: chmod -R o+rX {script.parent}")
    if safety.heavy_modules() is None:
        logger.warning("The heavy image was not built: programs run only with the standard library")
    for container in client.containers.list(all=True, filters={"label": [f"{name}={value}" for name, value in LABEL.items()]}, sparse=True):
        try:
            container.remove(force=True)
        except docker.errors.APIError as error:
            logger.warning(f"Could not remove an old container: {error}")


async def in_thread(function, *arguments, **options):
    return await asyncio.get_running_loop().run_in_executor(threads, partial(function, *arguments, **options))


def create(image, memory, script, folder, terminal, environment):
    """A container that cannot reach the network, the host or other students' programs."""
    mounts = {str(config.SANDBOX): {"bind": "/sandbox", "mode": "ro"}, str(folder): {"bind": "/channel", "mode": "ro"},
              str(RECORDER.parent): {"bind": "/recorder", "mode": "ro"}}
    return podman().containers.create(
        image.name,
        command=["python3", "-u", f"/sandbox/{script}"],
        labels=LABEL,
        working_dir="/app",
        stdin_open=terminal,
        tty=terminal,
        network_mode="none",
        user="65534:65534",  # nobody
        cap_drop=["ALL"],
        security_opt=["no-new-privileges"],
        read_only=True,
        tmpfs={"/app": "size=10m,mode=1777,noexec,nosuid,nodev", "/tmp": f"size={image.scratch},mode=1777,noexec,nosuid,nodev"},
        volumes=mounts,
        mem_limit=memory,
        memswap_limit=memory,
        nano_cpus=int(image.cpus * 1e9),
        pids_limit=image.processes,
        environment={
            "PYTHONIOENCODING": "utf-8",
            "PYTHON_COLORS": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
            "HOME": "/tmp",
            "TERM": "dumb",     # help() prints the text, instead of starting another program
            "MPLCONFIGDIR": "/tmp/matplotlib",
            # One thread for each student's calculations.
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            **environment,
        },
    )


# --- REQUESTS ---


def valid_name(name):
    return (isinstance(name, str) and 0 < len(name.encode()) <= 120 and not name.startswith(".")
            and not re.search(r'[/\\\x00-\x1f\x7f]', name))


@dataclass
class Request:
    """A program and the files that it can open."""

    name: str
    code: str
    files: dict[str, bytes]
    image: config.Image = None
    modules: set[str] = field(default_factory=set)

    @classmethod
    def read(cls, data):
        name, code, sent = data.get("name") or "programa.py", data.get("code") or "", data.get("files") or []
        if not valid_name(name) or not name.endswith(".py") or not isinstance(code, str) or not isinstance(sent, list):
            raise Refused("[Erro] Pedido inválido.")
        files = {}
        try:
            for item in sent:
                if not valid_name(item["name"]):
                    raise Refused("[Erro] Há um arquivo com nome inválido.")
                files[item["name"]] = base64.b64decode(item["d"], validate=True)
        except (KeyError, TypeError, binascii.Error):
            raise Refused("[Erro] Pedido inválido.") from None
        files.pop(name, None)
        if len(files) > config.MAX_FILES or sum(map(len, files.values())) + len(code) > config.MAX_FILES_BYTES:
            raise Refused(f"[Limite] Os arquivos passam de {config.MAX_FILES_BYTES // 2**20} MB ou de {config.MAX_FILES} arquivos.")
        return cls(name, code, files)

    def check(self):
        """Refuses forbidden operations and chooses the image."""
        own, self.modules = safety.follow_imports(self.code, self.files)
        for name, code in {self.name: self.code, **own}.items():
            if error := safety.check_code_safety(code):
                raise Refused(error if name == self.name else f"{error} (em {name})")
        self.image = safety.choose_image(self.modules)
        if self.image is None:
            raise Refused(NOT_BUILT)

    @property
    def pictures(self):
        return self.image is config.HEAVY


class Slot:
    """The right of a student to use a container: one for each, up to the limit of the server."""

    def __init__(self, username):
        self.username, self.taken = username, False

    async def __aenter__(self):
        # Who goes back and runs again waits for the end of the previous execution.
        for _ in range(30):
            if self.username not in active_users:
                break
            await asyncio.sleep(0.1)
        if self.username in active_users:
            raise Refused("[Access Denied] User already active.")
        if slots.locked():
            raise Refused("[Server Busy] Please wait...")
        active_users.add(self.username)
        self.taken = True
        try:
            await slots.acquire()
        except BaseException:
            active_users.discard(self.username)
            raise

    async def __aexit__(self, *_):
        active_users.discard(self.username)
        slots.release()


# --- CHANNEL ---


class BadMessage(Exception):
    pass


class ChannelServer:
    """The side of PyPAM in the conversation described in sandbox/channel.py."""

    def __init__(self, request, orders, limits, receive):
        self.request, self.orders, self.limits, self.receive = request, orders, limits, receive
        self.counts, self.connected, self.finished = {}, False, asyncio.Event()

    async def __aenter__(self):
        # Only PyPAM enters the outer folder. The container sees the inner one.
        self.outer = Path(tempfile.mkdtemp(prefix="pypam_"))
        self.folder = self.outer / "channel"
        self.folder.mkdir()
        self.folder.chmod(0o755)
        self.server = await asyncio.start_unix_server(self.talk, self.folder / "socket", limit=65536)
        (self.folder / "socket").chmod(0o666)
        return self

    async def __aexit__(self, *_):
        self.server.close()
        # Not in a thread: when the student leaves, whatever waits here may be cancelled.
        shutil.rmtree(self.outer, ignore_errors=True)

    async def talk(self, reader, writer):
        if self.connected:      # only the first connection, made before the student's code
            writer.close()
            return
        self.connected = True
        try:
            for name, data in {**self.request.files, self.request.name: self.request.code.encode("utf-8", "replace")}.items():
                writer.write(json.dumps({"t": "file", "name": name, "size": len(data)}).encode() + b"\n" + data)
                await writer.drain()
            writer.write(json.dumps({"t": "go", "name": self.request.name, "pictures": self.request.pictures,
                                     "modules": sorted(self.request.modules), **self.orders}).encode() + b"\n")
            await writer.drain()
            while line := await reader.readline():
                kind, message, data = await self.read(line, reader)
                if kind == "done":
                    break
                await self.receive(kind, message, data)
        except (BadMessage, ValueError, asyncio.IncompleteReadError) as error:
            logger.warning(f"MISBEHAVIOR: invalid message from a container: {error!r}")
        except ConnectionError:
            pass
        finally:
            self.finished.set()
            writer.close()

    async def read(self, line, reader):
        """A message, if its kind, number and size are within the limits."""
        message = json.loads(line)
        kind = message.get("t") if isinstance(message, dict) else None
        if kind == "done":
            return kind, message, None
        if kind not in self.limits:
            raise BadMessage("unknown kind")
        most, largest, total = self.limits[kind]
        size = message.get("size", 0)
        if type(size) is not int or not 0 <= size <= largest:
            raise BadMessage(f"size of {kind}")
        count, used = self.counts.get(kind, (0, 0))
        if count >= most or used + size > total:
            raise BadMessage(f"too many of {kind}")
        self.counts[kind] = count + 1, used + size
        return kind, message, await reader.readexactly(size) if size else b""


# --- RUN ---


async def tell(ws, message):
    """Sends a message to the browser, if the student is still there."""
    try:
        await ws.send_json(message)
    except (RuntimeError, WebSocketDisconnect):
        pass


async def run(ws, username, data):
    """Runs a program with the browser as its terminal. Returns nothing: it sends everything."""
    log = {"extra": {"user": username}}
    request = Request.read(data)
    request.check()
    seed = secrets.randbelow(2**32)

    async def receive(kind, message, content):
        if kind == "input" and isinstance(message.get("line"), str):
            await tell(ws, {"t": "input", "d": message["line"]})
        elif kind == "picture":
            await tell(ws, {"t": "pic", "d": base64.b64encode(content).decode()})
        elif kind == "file":
            if not valid_name(message.get("name")):
                raise BadMessage("name of file")
            await tell(ws, {"t": "file", "name": message["name"], "d": base64.b64encode(content).decode()})

    limits = {"input": (10_000, 0, 0), "picture": (config.MAX_PICTURES + 1, config.MAX_PICTURE_BYTES, 40 * 2**20),
              "file": (config.MAX_FILES, 10 * 2**20, 10 * 2**20)}
    orders = {"seed": seed, "interval": config.PICTURE_INTERVAL, "most": config.MAX_PICTURES}
    container = terminal = output = typing = ended = None
    async with ChannelServer(request, orders, limits, receive) as channel:
        try:
            logger.info(f"Spawning container for {username}", **log)
            container = await in_thread(
                create, request.image, request.image.run_memory, "run-program.py", channel.folder, True,
                {"PYTHONHASHSEED": str(seed), "MPLBACKEND": "module://live_window"})
            # The replay repeats the same random numbers and the same order of sets.
            await tell(ws, {"t": "start", "seed": seed})
            # Connected before it starts, not to lose the first characters.
            terminal = await in_thread(container.attach_socket,
                                       params={"stdin": 1, "stdout": 1, "stderr": 1, "stream": 1})
            await in_thread(container.start)
            output = asyncio.create_task(forward_output(ws, terminal))
            typing = asyncio.create_task(forward_typing(ws, terminal))
            ended = asyncio.create_task(in_thread(container.wait, timeout=config.EXECUTION_TIMEOUT + 60))
            done, _ = await asyncio.wait({typing, ended}, timeout=config.EXECUTION_TIMEOUT,
                                         return_when=asyncio.FIRST_COMPLETED)
            timed_out = not done
            if timed_out:
                logger.warning(f"MISBEHAVIOR: Execution timeout for {username}", **log)
                await stop(container, channel)
            elif ended not in done:     # the student left
                return
            await asyncio.wait({output}, timeout=2)
            if channel.connected:
                await asyncio.wait({asyncio.ensure_future(channel.finished.wait())}, timeout=5)
            await in_thread(container.reload)
            state = container.attrs["State"]
            code = 137 if timed_out else state["ExitCode"]
            if timed_out:
                message = f"[Execution Timeout] Script killed after {config.EXECUTION_TIMEOUT}s."
            elif state.get("OOMKilled"):
                logger.warning(f"MISBEHAVIOR: OOM Killed for {username} ({request.image.run_memory})", **log)
                message = (f"[Resource Limit] Out of Memory: Script exceeded {request.image.run_memory}. "
                           "Os arquivos salvos nesta execução foram perdidos.")
            elif code == 137:
                logger.warning(f"MISBEHAVIOR: Container killed for {username}", **log)
                message = "[Resource Limit] Script terminated (Likely hit process limit)."
            else:
                message = ""
            if message:
                await tell(ws, {"t": "out", "d": f"\n{message}\n"})
            logger.info(f"Execution finished for {username} (Exit Code: {code})", **log)
            await tell(ws, {"t": "end", "c": code})
        finally:
            for task in (output, typing):
                if task:
                    task.cancel()
            if container:
                await asyncio.shield(remove(container, terminal))
            if ended:
                await asyncio.wait({ended}, timeout=5)


async def forward_output(ws, terminal):
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    while data := await in_thread(terminal.read, 4096):
        if text := decoder.decode(data):
            await tell(ws, {"t": "out", "d": text})


async def forward_typing(ws, terminal):
    """Ends when the student closes the terminal."""
    try:
        while True:
            message = await ws.receive_json()
            if message.get("t") == "in":
                await in_thread(os.write, terminal.fileno(), str(message.get("d") or "").encode())
    except Exception:
        return


async def stop(container, channel):
    """Lets the program send the files it saved before it is killed."""
    try:
        await in_thread(container.kill, signal="SIGTERM")
        await asyncio.wait_for(channel.finished.wait(), 3)
    except (docker.errors.APIError, TimeoutError):
        pass
    try:
        await in_thread(container.kill)
    except docker.errors.APIError:
        pass        # it has already ended


async def remove(container, terminal=None):
    # Killed first: the removal alone waits 10 s for a program that ignores the request to stop.
    try:
        await in_thread(container.kill)
    except docker.errors.APIError:
        pass        # it has already ended
    try:
        await in_thread(container.remove, force=True)
    except docker.errors.NotFound:
        pass
    except Exception as error:
        logger.error(f"Failed to remove container: {error}")
    if terminal:
        # Left to Python, the connection is closed in the wrong order, with an error in the log.
        terminal._response.close()


# --- REPLAY ---


async def record(username, data):
    """The recording of a program, as JSON, with the lines typed and the seed of its execution."""
    log = {"extra": {"user": username}}
    request = Request.read(data)
    request.check()
    inputs, seed = data.get("inputs") or [], data.get("seed")
    if (not isinstance(inputs, list) or not all(isinstance(line, str) for line in inputs)
            or type(seed) is not int or not 0 <= seed < 2**32):
        raise Refused("[Erro] Pedido inválido.")
    recording = None

    async def receive(kind, message, content):
        nonlocal recording
        recording = content

    orders = {"seed": seed, "inputs": inputs, "steps": config.REPLAY_STEPS, "every": config.REPLAY_PICTURES}
    limits = {"recording": (1, config.MAX_REPLAY_BYTES, config.MAX_REPLAY_BYTES)}
    container = creating = None
    async with ChannelServer(request, orders, limits, receive) as channel:
        try:
            logger.info(f"Recording a program of {username}", **log)
            creating = asyncio.ensure_future(in_thread(
                create, request.image, request.image.replay_memory, "replay-program.py", channel.folder, False,
                {"PYTHONHASHSEED": str(seed), "MPLBACKEND": "module://program_pictures.matplotlib_window"}))
            container = await asyncio.shield(creating)
            await in_thread(container.start)
            ended = asyncio.create_task(in_thread(container.wait, timeout=config.REPLAY_TIMEOUT + 60))
            finished = asyncio.create_task(channel.finished.wait())
            done, _ = await asyncio.wait({ended, finished}, timeout=config.REPLAY_TIMEOUT, return_when=asyncio.FIRST_COMPLETED)
            if ended in done and channel.connected:
                await asyncio.wait({finished}, timeout=5)
            finished.cancel()
            if recording is None:
                if not done:
                    raise Refused("[Limite] O passo a passo deste programa demorou demais.")
                await in_thread(container.reload)
                if container.attrs["State"].get("OOMKilled"):
                    raise Refused("[Limite] O passo a passo deste programa usa memória demais.")
                logger.error(f"No recording: {(await in_thread(container.logs, tail=20)).decode(errors='replace')}", **log)
                raise Refused("[Erro] Não foi possível gravar o passo a passo deste programa.")
        finally:
            if creating and not container:      # the student left while it was being created
                await asyncio.wait({creating})
                container = None if creating.exception() else creating.result()
            if container:
                await asyncio.shield(remove(container))
    try:
        result = await in_thread(json.loads, recording)
        if not isinstance(result, dict) or not isinstance(result.get("steps"), list) or not result["steps"]:
            raise ValueError("not a recording")
    except (ValueError, RecursionError):
        raise Refused("[Erro] Não foi possível gravar o passo a passo deste programa.") from None
    return recording
