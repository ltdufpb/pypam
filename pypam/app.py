"""Pages, login and administration, and the two routes that run programs."""

import asyncio
import hashlib
import logging
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from python_program_visualizer import WEB as VISUALIZER
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware

from . import auth, config, execution


class UserFilter(logging.Filter):
    """Every line of the log has a user."""

    def filter(self, record):
        if not hasattr(record, "user"):
            record.user = "system"
        return True


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("pypam")
logger.addFilter(UserFilter())


@asynccontextmanager
async def lifespan(app: FastAPI):
    await execution.in_thread(execution.prepare)
    logger.info(f"PyPAM started. Port: {config.PORT}, users at the same time: {config.MAX_CONCURRENT_USERS}")
    yield
    execution.podman().close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    SessionMiddleware,
    secret_key=config.SECRET_KEY,
    same_site="lax",
    https_only=config.HTTPS_ENABLED,
)
# The editor drops from ~370 KB to ~125 KB, and a replay of text to a tenth or less.
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global handler to catch unhandled errors and prevent leaking tracebacks."""
    logger.exception(f"Unhandled server error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "msg": "Internal server error. Please contact the administrator.",
        },
    )


@app.post("/login")
async def login(data: dict, request: Request):
    """
    Endpoint for student authentication.

    Args:
        data (dict): JSON containing 'username' and 'password'.
    """
    ip = request.client.host
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not auth.can_attempt(ip):
        wait_time = config.BRUTE_FORCE_COOLDOWN // 60
        logger.warning(
            f"Brute-force blocked for {ip} (Waiting {wait_time} min)",
            extra={"user": username or "unknown"},
        )
        return {"success": False, "msg": f"Wait {wait_time} min before trying again."}

    users = auth.get_students()
    if username in users:
        stored_password = users[username]
        if auth.verify_password(password, stored_password):
            logger.info(
                f"Student Login: {username} (Successful)", extra={"user": username}
            )
            auth.failed_logins.pop(ip, None)
            request.session["user"] = username
            request.session["role"] = "student"
            return {"success": True}

    # Record failure
    auth.record_failure(ip)

    # Artificial delay to thwart automated attacks
    await asyncio.sleep(1)

    logger.warning(
        f"Student Login: {username} (Failed - Invalid credentials)",
        extra={"user": username},
    )
    return {"success": False}


@app.get("/me")
async def me(request: Request):
    username = request.session.get("user")
    role = request.session.get("role")
    if username and role == "student":
        return {"authenticated": True, "username": username}
    return {"authenticated": False}


@app.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return {"success": True}


@app.post("/admin/login")
async def admin_login(data: dict, request: Request):
    """
    Endpoint for administrator authentication.
    """
    ip = request.client.host
    admins = auth.get_admins()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not auth.can_attempt(ip):
        wait_time = config.BRUTE_FORCE_COOLDOWN // 60
        logger.warning(
            f"Brute-force blocked for {ip} (Waiting {wait_time} min)",
            extra={"user": username or "admin"},
        )
        return {"success": False, "msg": f"Wait {wait_time} min before trying again."}

    if username in admins:
        if auth.verify_password(password, admins[username]):
            logger.info(
                f"Admin Login: {username} (Successful)", extra={"user": username}
            )
            auth.failed_logins.pop(ip, None)
            request.session["user"] = username
            request.session["role"] = "admin"
            return {"success": True}

    # Record failure
    auth.record_failure(ip)

    # Artificial delay
    await asyncio.sleep(1)

    logger.warning(
        f"Admin Login: {username} (Failed - Invalid credentials)",
        extra={"user": username},
    )
    return {"success": False}


@app.post("/admin/get_users")
async def get_users(request: Request):
    """
    Fetches the list of students. Passwords are excluded for security.
    """
    if request.session.get("role") != "admin":
        return JSONResponse({"success": False, "msg": "Unauthorized"}, status_code=403)
    users = auth.get_students()
    return {"success": True, "users": sorted(list(users.keys()))}


@app.post("/admin/save_user")
async def save_user(data: dict, request: Request):
    """
    Updates an existing student or creates a new one.
    Handles password resetting (blank password = no change).
    """
    if request.session.get("role") != "admin":
        return JSONResponse({"success": False, "msg": "Unauthorized"}, status_code=403)

    u = request.session.get("user")
    new_u = (data.get("username") or "").strip()
    new_p = (data.get("password") or "").strip()
    old_u = (data.get("old_username") or "").strip()

    if not new_u or ":" in new_u:
        return {"success": False, "msg": "Invalid username"}

    users = auth.get_students()
    if old_u and old_u in users:
        # Edit existing student logic
        if new_p:
            final_p = auth.get_password_hash(new_p)
        else:
            final_p = users[old_u]

        if old_u != new_u:
            del users[old_u]  # Handle username change
            logger.info(
                f"Student renamed: {old_u} to {new_u} (Admin: {u})", extra={"user": u}
            )
        else:
            logger.info(
                f"Student password updated: {new_u} (Admin: {u})", extra={"user": u}
            )
        users[new_u] = final_p
    else:
        # New student logic
        if not new_p:
            return {"success": False, "msg": "Password required"}
        users[new_u] = auth.get_password_hash(new_p)
        logger.info(f"New student created: {new_u} (Admin: {u})", extra={"user": u})

    auth.save_students(users)
    return {"success": True}


@app.post("/admin/delete_user")
async def delete_user(data: dict, request: Request):
    """
    Deletes a student from the database.
    """
    if request.session.get("role") != "admin":
        return JSONResponse({"success": False, "msg": "Unauthorized"}, status_code=403)

    u = request.session.get("user")
    target = (data.get("username") or "").strip()
    users = auth.get_students()
    if target in users:
        del users[target]
        auth.save_students(users)
        logger.info(f"Student deleted: {target} (Admin: {u})", extra={"user": u})
    return {"success": True}


# --- PROGRAMS ---


def student_of(connection):
    """The student with an open session, for a request or a WebSocket."""
    return connection.session.get("user") if connection.session.get("role") == "student" else None


@app.websocket("/ws")
async def run_code(ws: WebSocket):
    """Runs a program. The first message has the program and the files; the others, what is typed."""
    await ws.accept()
    username = student_of(ws)
    try:
        if not username:
            logger.warning("Unauthorized WebSocket access attempt")
            await ws.send_json({"t": "auth_error"})
            return
        try:
            async with execution.Slot(username):
                data = await asyncio.wait_for(ws.receive_json(), 60)
                await execution.run(ws, username, data if isinstance(data, dict) else {})
        except execution.Refused as reason:
            logger.warning(f"Refused for {username}: {reason}", extra={"user": username})
            await ws.send_json({"t": "out", "d": f"\n{reason}\n"})
            await ws.send_json({"t": "end", "c": 1})
        except (WebSocketDisconnect, TimeoutError):
            return
        except Exception:
            logger.exception(f"Exception during code execution for {username}", extra={"user": username})
            await ws.send_json({"t": "out", "d": "\n[Erro] Falha no servidor. Tente de novo.\n"})
            await ws.send_json({"t": "end", "c": 1})
    except (WebSocketDisconnect, RuntimeError):
        pass        # the student left
    finally:
        try:
            await ws.close()
        except RuntimeError:
            pass


async def unless_gone(request, work):
    """The result of some work, or None if the browser closes the connection, which cancels it."""

    async def gone():
        while (await request.receive())["type"] != "http.disconnect":
            pass

    working, leaving = asyncio.ensure_future(work), asyncio.ensure_future(gone())
    try:
        await asyncio.wait({working, leaving}, return_when=asyncio.FIRST_COMPLETED)
        if working.done():
            return working.result()
        working.cancel()
        await asyncio.wait({working})
        return None
    finally:
        leaving.cancel()


@app.post("/replay")
async def replay(request: Request):
    """Records a program that has just run, for the step-by-step view. Nothing is kept."""
    username = student_of(request)
    if not username:
        return JSONResponse({"msg": "Entre de novo."}, status_code=403)
    size = request.headers.get("content-length", "")
    if not size.isdigit() or int(size) > config.MAX_REQUEST_BYTES:
        return JSONResponse({"msg": "Os arquivos são grandes demais."}, status_code=413)
    try:
        async with execution.Slot(username):
            data = await request.json()
            recording = await unless_gone(request, execution.record(username, data if isinstance(data, dict) else {}))
    except (execution.Refused, ValueError) as reason:
        return JSONResponse({"msg": str(reason)}, status_code=400)
    if recording is None:
        return Response(status_code=499)        # nobody is going to read it
    return Response(recording, media_type="application/json")


# --- PAGES ---


class CachedStaticFiles(StaticFiles):
    """Files that browsers may keep for a year; pages link them with ?v=<fingerprint>."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


FOLDERS = {"static": config.WEB, "visualizer": VISUALIZER}
for name, folder in FOLDERS.items():
    app.mount(f"/{name}", CachedStaticFiles(directory=folder), name=name)


def page(name):
    """A page whose links have the fingerprint of each file: a change makes browsers fetch it again."""

    def link(found):
        content = (FOLDERS[found[1]] / found[2]).read_bytes()
        return f'"/{found[1]}/{found[2]}?v={hashlib.sha256(content).hexdigest()[:12]}"'

    html = (config.WEB / name).read_text(encoding="utf-8")
    return re.sub(rf'"/({"|".join(FOLDERS)})/([\w.-]+)"', link, html)


STUDENT_PAGE, ADMIN_PAGE = page("student.html"), page("admin.html")


@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse(STUDENT_PAGE, headers={"Cache-Control": "no-cache"})


@app.get("/admin", response_class=HTMLResponse)
def admin():
    return HTMLResponse(ADMIN_PAGE, headers={"Cache-Control": "no-cache"})
