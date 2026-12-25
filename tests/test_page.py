"""The whole page in a real browser, at the sizes of a phone and of a computer.

BROWSER=firefox or BROWSER=webkit runs them in another one, and BROWSER_PATH says where it is.
"""

import http.server
import io
import json
import os
import threading
import time
import zipfile
from functools import partial
from pathlib import Path

import pytest
from playwright.sync_api import Error, sync_playwright

import serve

KIND = os.getenv("BROWSER", "chromium")


class Server:
    """The server of serve.py, which can also disappear, as the internet does."""

    def __init__(self, site=serve.SITE):
        self.site, self.requests, self.broken = site, [], False
        outer = self

        class Handler(serve.Handler):
            def do_GET(self):
                outer.requests.append(self.path)
                if outer.broken and self.path.endswith(".whl"):     # as the login page of a Wi-Fi network does
                    self.send_response(200)
                    self.end_headers()
                    return self.wfile.write(b"<html>Entre na rede</html>")
                super().do_GET()
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=site))
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.address = f"http://localhost:{self.http.server_port}/"

    def stop(self):
        self.http.shutdown()
        self.http.server_close()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        path = os.getenv("BROWSER_PATH") or (KIND == "chromium" and Path("/usr/bin/chromium").exists() and "/usr/bin/chromium")
        options = {"executable_path": path} if path else {}
        made = getattr(playwright, KIND).launch(**options)
        yield made
        made.close()


@pytest.fixture(scope="session")
def server():
    made = Server()
    yield made
    made.stop()


class Page:
    def __init__(self, page, address):
        self.page, self.errors, self.answers, self.dialogs = page, [], [], []
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        page.on("dialog", self.answer)
        page.goto(address)
        page.wait_for_selector("#editor-view", state="visible")

    def answer(self, dialog):
        self.dialogs.append(dialog.message)
        answer = self.answers.pop(0) if self.answers else None
        dialog.accept(answer) if answer else dialog.accept()

    def __getattr__(self, name):
        return getattr(self.page, name)

    def until(self, expression, seconds=40):
        limit = time.monotonic() + seconds
        while time.monotonic() < limit:
            try:
                if self.page.evaluate(expression):
                    return
            except Error as error:      # the page was opening again
                if "context was destroyed" not in str(error):
                    raise
            time.sleep(0.05)
        raise AssertionError(f"waited for {expression}; terminal: {self.output()[-1500:]!r}; errors: {self.errors}")

    def write(self, code):
        self.page.evaluate("(code) => { setEditorText(code); scheduleSave(); }", code)

    def output(self):
        return self.page.evaluate("termText.data")

    def start(self, code=None):
        if code is not None:
            self.write(code)
        self.page.click("#run")

    def finish(self, seconds=40):
        self.until("termText.data.includes('[Status:') || termText.data.includes('[O Python parou')", seconds)
        return self.output()

    def run(self, code, seconds=40):
        self.start(code)
        return self.finish(seconds)

    def files(self):
        return self.page.evaluate("listFiles().then((files) => files.map((file) => file.name).sort())")


@pytest.fixture(params=["computer", "phone"])
def both(browser, server, request):
    yield from opened(browser, server, request.param == "phone")


@pytest.fixture
def page(browser, server):
    yield from opened(browser, server, False)


@pytest.fixture
def phone(browser, server):
    yield from opened(browser, server, True)


def opened(browser, server, small):
    options = {"viewport": {"width": 390, "height": 780}, "has_touch": True, "device_scale_factor": 2} if small else {"viewport": {"width": 1280, "height": 800}}
    if small and KIND != "firefox":
        options["is_mobile"] = True
    context = browser.new_context(**options)
    made = Page(context.new_page(), server.address)
    yield made
    context.close()
    assert not made.errors


def zipped(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return data.getvalue()


def test_input_output_and_steps(both):
    both.start("nome = input('Nome: ')\nfor i in range(2):\n    print('Olá,', nome, i)")
    both.until("termText.data.includes('Nome:')")
    both.keyboard.type("Zés")
    both.keyboard.press("Backspace")
    both.keyboard.press("Enter")
    assert both.finish() == "Nome: Zé\nOlá, Zé 0\nOlá, Zé 1\n\n\n[Status: 0]"
    both.click("#replay")
    both.until("!!replay?.drawn")
    recording = both.evaluate("replay.recording")
    assert recording["output"] == "Nome: Zé\nOlá, Zé 0\nOlá, Zé 1\n" and len(recording["steps"]) > 4
    both.click("#replay-back")
    both.click("#back")
    assert both.is_visible("#editor-view")
    # Nothing goes past the sides of the screen.
    assert both.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_interrupting_and_leaving(page):
    page.start("import time\nopen('a.txt', 'w').write('x')\nprint('começou')\nwhile True: time.sleep(0.01)")
    page.until("termText.data.includes('começou')")
    page.keyboard.press("Control+c")
    assert "KeyboardInterrupt" in page.finish() and page.output().endswith("[Status: 130]")
    page.click("#back")
    page.start("open('b.txt', 'w').write('x')\nprint('começou')\nwhile True: pass")
    page.until("termText.data.includes('começou')")
    page.click("#back")
    page.until("listFiles().then((files) => files.some((file) => file.name === 'b.txt'))", 10)


def test_endless_output_does_not_freeze_the_page(page):
    page.start("i = 0\nwhile True:\n    print(i); i += 1")
    page.until("termText.data.length > 100000")
    start = time.monotonic()
    page.click("#back")
    assert page.is_visible("#editor-view") and time.monotonic() - start < 3
    assert "ainda funciona" in page.run("print('ainda funciona')")


def test_long_output_is_shown_whole(page):
    code = "for i in range(3000): print(i, 'linha')\nfor i in range(100): print('.', end='', flush=True)\nprint(input('\\nfim? '))"
    page.start(code)
    page.until("termText.data.includes('fim?')")
    page.keyboard.type("sim")
    page.keyboard.press("Enter")
    expected = "".join(f"{i} linha\n" for i in range(3000)) + "." * 100 + "\nfim? sim\nsim\n"
    assert page.finish() == expected + "\n\n[Status: 0]"
    # One row for each line: the blocks add none. The last ones are the dots, the question, the answer, two empty and the status.
    row = page.evaluate("parseFloat(getComputedStyle(term).lineHeight)")
    assert abs((page.evaluate("term.scrollHeight") - 40) / row - 3006) < 1.5
    page.click("#back")
    page.start("while True: print('x' * 79)")
    page.until("termText.data.length > 150000")
    time.sleep(1)
    assert page.evaluate("termText.data.length") <= 200000
    page.click("#back")
    # When the page is busy, a lot arrives at once.
    shown = page.evaluate("() => { termText.clear(); write(('x'.repeat(79) + '\\n').repeat(3000) + 'fim'); return termText.data; }")
    assert 195000 < len(shown) <= 200000 and shown.endswith("x\nfim")


def test_too_much_memory_and_recursion(page):
    assert "MemoryError" in page.run("a = []\nwhile True: a.append(bytearray(50_000_000))")
    page.click("#back")
    assert "RecursionError" in page.run("def f(): f()\nf()")


def test_files_folders_and_zip(page):
    page.click("#file-button")
    page.set_input_files("#upload", {"name": "jogo.zip", "mimeType": "application/zip", "buffer": zipped(
        {"jogo/main.py": "import os, ajuda\nprint(ajuda.x, open('dados/n.txt').read(), os.getcwd())\nopen('dados/novo.txt', 'w').write('ok')", "jogo/ajuda.py": "x = 7",
         "jogo/dados/n.txt": "Ação", "jogo/.git/config": "x", "__MACOSX/jogo/._main.py": "x"})})
    page.until("current === 'jogo/main.py'")
    page.start()
    assert page.finish().startswith("7 Ação /app/jogo\n")
    page.until("listFiles().then((files) => files.length === 5)")
    project = ["jogo/ajuda.py", "jogo/dados/n.txt", "jogo/dados/novo.txt", "jogo/main.py"]
    assert page.files() == [*project, "programa.py"]
    page.click("#back")
    page.click("#file-button")
    page.click("button[aria-label='Abrir a pasta dados/']")
    page.until("document.querySelectorAll('#file-list li').length === 2")
    page.click("#folder-path button")
    page.click("#folder-path button")
    with page.expect_download() as download:
        page.click("button[aria-label='Baixar a pasta jogo/']")
    with zipfile.ZipFile(download.value.path()) as archive:
        assert archive.testzip() is None and sorted(archive.namelist()) == project and archive.read("jogo/dados/n.txt").decode() == "Ação"
    page.click("button[aria-label='Excluir a pasta jogo/']")
    page.until("listFiles().then((files) => !files.some((file) => file.name.startsWith('jogo/')))")


def test_new_file_rename_and_reload(page):
    page.click("#file-button")
    page.answers = ["soma"]
    page.click("#new-file")
    page.until("current === 'soma.py'")
    page.write("print(1 + 1)")
    page.click("#file-button")
    page.answers = ["conta.py"]
    page.click("button[aria-label='Renomear soma.py']")
    page.until("current === 'conta.py'")
    page.reload()
    page.until("typeof current === 'string' && current === 'conta.py'")
    page.start()
    assert page.finish().startswith("2\n")


def test_all_the_packages(page):
    names = ("numpy", "scipy", "pandas", "sklearn", "skimage", "statsmodels", "sympy", "matplotlib", "PIL", "pygame")
    output = page.run("import " + ", ".join(names) + "\nfrom PIL import Image\nImage.new('RGB', (9, 9)).show()\nprint('fim')", 90)
    assert output.startswith("fim\n") and page.inner_text("#picture-count") == "1 de 1"


def test_pictures(page):
    page.run("import matplotlib.pyplot as plt\nfor i in range(3):\n    plt.plot([1, i])\n    plt.show()", 60)
    assert page.inner_text("#picture-count") == "3 de 3"
    page.keyboard.press("ArrowLeft")
    assert page.inner_text("#picture-count") == "2 de 3"
    page.click("#replay")
    page.until("!!replay?.drawn", 60)
    assert page.evaluate("replay.recording.pictures.length") == 3


CLICKS = """import tkinter as tk
root = tk.Tk(); root.geometry('300x200')
tk.Button(root, text='A', command=lambda: print('botão')).place(x=0, y=0, width=300, height=100)
entry = tk.Entry(root); entry.place(x=0, y=100, width=300, height=40)
entry.bind('<Return>', lambda event: (print(entry.get()), root.destroy()))
entry.bind('<B1-Motion>', lambda event: print('arrastou'))
print('pronto'); root.mainloop()"""


def test_clicks_in_a_window(both):
    both.start(CLICKS)
    both.until("liveScreen.has()")
    box = both.locator("#screen-canvas").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 4
    touch = both.evaluate("matchMedia('(pointer: coarse)').matches")
    both.touchscreen.tap(x, y) if touch else both.mouse.click(x, y)
    both.until("termText.data.includes('botão')")
    y = box["y"] + box["height"] * 0.6
    if touch:
        both.touchscreen.tap(x, y)
        both.click("#screen-keyboard")
    else:
        both.mouse.click(x, y)
    both.keyboard.type("Oi")
    both.keyboard.press("Enter")
    assert "Oi\n" in both.finish()


GAME = """import pygame, random
pygame.init()
screen = pygame.display.set_mode((640, 360))
clock = pygame.time.Clock()
x, frames = 300, 0
pygame.mixer.Sound(buffer=bytes(40000)).play()
running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False
        if event.type == pygame.MOUSEBUTTONDOWN: print('clique', event.pos)
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE: print('pulo')
    if pygame.key.get_pressed()[pygame.K_RIGHT]: x += 5
    screen.fill((20, 30, 60)); pygame.draw.rect(screen, (250, 200, 0), (x, 100, 40, 40)); pygame.display.flip(); clock.tick(60); frames += 1
print('fim', x > 300, clock.get_fps() > 40)"""


def test_a_game(page):
    page.start(GAME)
    page.until("liveScreen.has()", 60)
    box = page.locator("#screen-canvas").bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.keyboard.press("Space")
    page.keyboard.down("ArrowRight")
    time.sleep(1)
    page.keyboard.up("ArrowRight")
    page.click("#screen-close")
    output = page.finish()
    x, y = eval(output.splitlines()[0].removeprefix("clique "))
    assert abs(x - 320) < 3 and abs(y - 180) < 3 and "pulo" in output and "fim True True" in output
    assert page.is_disabled("#replay")


def test_a_game_on_a_phone(phone):
    if not phone.evaluate("matchMedia('(pointer: coarse)').matches"):
        pytest.skip("this browser does not imitate a phone")
    phone.start(GAME.replace("K_SPACE", "K_j").replace("K_RIGHT", "K_d"))
    phone.until("document.querySelectorAll('#pad button').length === 2", 60)     # only the keys that it uses
    for name in ("KeyJ", "KeyD"):
        button = phone.locator(f"#pad button[aria-label={name}]")
        button.dispatch_event("pointerdown", {"pointerId": 1})
        time.sleep(0.5)
        button.dispatch_event("pointerup", {"pointerId": 1})
    phone.click("#screen-close")
    assert "pulo" in phone.finish() and "fim True" in phone.output()
    # Only letters and digits have buttons.
    phone.click("#back")
    phone.start(GAME)
    phone.until("liveScreen.has()", 60)
    time.sleep(0.5)
    assert phone.evaluate("byId('pad').childElementCount") == 0


WALK = """import pygame
pygame.init(); pygame.display.set_mode((320, 200)); print('pronto')
while True:
    event = pygame.event.wait()
    keys = pygame.key.get_pressed()
    # if keys[pygame.K_LEFT]: old way
    if event.type == pygame.QUIT: break
    if keys[pygame.K_w] or keys[pygame.K_a] or keys[pygame.K_s]: pass
    if keys[pygame.K_d]: print('direita')
print('fim')"""


def test_buttons_of_a_game_with_letters(phone):
    if not phone.evaluate("matchMedia('(pointer: coarse)').matches"):
        pytest.skip("this browser does not imitate a phone")
    phone.start(WALK)
    phone.until("document.querySelectorAll('#pad button').length === 4", 60)
    phone.until("termText.data.includes('pronto')")
    # Far from the edges, where the phone takes the touches for itself
    phone.click("#screen-full")
    phone.until("document.body.classList.contains('full-screen')")
    edges = "(() => { const all = [...document.querySelectorAll('#pad button')].map((one) => one.getBoundingClientRect()); return [Math.min(...all.map((one) => one.left)), innerWidth - Math.max(...all.map((one) => one.right)), innerHeight - Math.max(...all.map((one) => one.bottom))]; })()"
    left, right, bottom = phone.evaluate(edges)
    assert left >= 32 and right >= 32 and bottom >= 56
    phone.click("#screen-full")
    button = phone.locator("#pad button[aria-label=KeyD]")
    button.dispatch_event("pointerdown", {"pointerId": 1})
    button.dispatch_event("pointerup", {"pointerId": 1})
    phone.until("termText.data.includes('direita')", 10)
    # The arrows have no buttons.
    phone.click("#back")
    phone.start(WALK.replace("# if keys[pygame.K_LEFT]: old way", "keys[pygame.K_LEFT], keys[pygame.K_RIGHT]"))
    phone.until("document.querySelectorAll('#pad button').length === 4", 60)


MANY_KEYS = """import pygame
pygame.init(); pygame.display.set_mode((320, 200))
keys = pygame.key.get_pressed()
keys[pygame.K_UP] or keys[pygame.K_w]; keys[pygame.K_DOWN] or keys[pygame.K_s]
[keys[key] for key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d, pygame.K_e, pygame.K_m, pygame.K_SPACE, pygame.K_LCTRL, pygame.K_LSHIFT)]
[keys[key] for key in (pygame.K_RSHIFT, pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_TAB, pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)]
while pygame.event.wait().type != pygame.QUIT: pass"""


def test_a_game_with_many_keys_on_a_phone(phone):
    if not phone.evaluate("matchMedia('(pointer: coarse)').matches"):
        pytest.skip("this browser does not imitate a phone")
    phone.set_viewport_size({"width": 360, "height": 740})
    phone.start(MANY_KEYS)
    phone.wait_for_selector("#pad button", state="visible", timeout=60000)
    keys = phone.evaluate(KEYS)
    assert rows(keys, "left") == ["1234", "WE", "ASD"] and rows(keys, "right") == ["M"]
    assert keys["2"]["x"] == keys["W"]["x"] == keys["S"]["x"] and keys["M"]["y"] == keys["S"]["y"]
    assert phone.evaluate("byId('pad').offsetHeight") < 300


KEYS = """Object.fromEntries([...document.querySelectorAll('#pad button')].map((one) => { const {x, y, width, height} = one.getBoundingClientRect();
    return [one.textContent, {x, y, width, height, side: one.parentElement.className.replace('pad-', '')}]; }))"""


def rows(keys, side):
    """The text of each row of one half, as seen on the page."""
    found = {}
    for name, key in sorted(keys.items(), key=lambda one: one[1]["x"]):
        if key["side"] == side:
            found[key["y"]] = found.get(key["y"], "") + name
    return [found[y] for y in sorted(found)]


def game_with(letters):
    return f"import pygame\npygame.init(); pygame.display.set_mode((320, 200))\n{', '.join('pygame.K_' + one for one in letters)}\nwhile pygame.event.wait().type != pygame.QUIT: pass"


ALL_KEYS = game_with("1234567890qwertyuiopasdfghjklzxcvbnm")


def test_each_half_of_the_keys_has_its_own_rows(phone):
    if not phone.evaluate("matchMedia('(pointer: coarse)').matches"):
        pytest.skip("this browser does not imitate a phone")
    phone.start(game_with("7wasd"))
    phone.wait_for_selector("#pad button", state="visible", timeout=60000)
    keys = phone.evaluate(KEYS)
    # The 7 does not bring an empty row to the left half.
    assert rows(keys, "left") == ["W", "ASD"] and rows(keys, "right") == ["7"] and keys["7"]["y"] == keys["S"]["y"]
    assert phone.evaluate("document.querySelector('.pad-left').offsetHeight") < 2 * 54 + 10


def test_all_the_keys_on_a_phone(phone):
    if not phone.evaluate("matchMedia('(pointer: coarse)').matches"):
        pytest.skip("this browser does not imitate a phone")
    phone.set_viewport_size({"width": 360, "height": 740})
    phone.start(ALL_KEYS)
    phone.wait_for_selector("#pad button", state="visible", timeout=60000)
    for width, height, edge in ((360, 740, 24), (800, 360, 28)):
        phone.set_viewport_size({"width": width, "height": height})
        time.sleep(0.5)
        keys = phone.evaluate(KEYS)
        assert rows(keys, "left") == ["12345", "QWERT", "ASDFG", "ZXCV"] and rows(keys, "right") == ["67890", "YUIOP", "HJKL", "BNM"]
        for column in ("1QAZ", "2WSX", "3EDC", "4RFV", "5TG", "6YHB", "7UJN", "8IKM", "9OL", "0P"):
            assert len({round(keys[one]["x"], 1) for one in column}) == 1, column
        for row in ("1234567890", "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"):
            assert len({round(keys[one]["y"], 1) for one in row}) == 1
            assert all(keys[a]["x"] + keys[a]["width"] < keys[b]["x"] for a, b in zip(row, row[1:]))
        now = phone.evaluate(PLACES)
        assert now["over"] == 0 and min(now["left"], now["right"]) >= edge - 0.1 and min(key["width"] for key in keys.values()) > 25, now


PLACES = """(() => { const game = byId('screen-canvas').getBoundingClientRect(), keys = [...document.querySelectorAll('#pad button')].map((one) => one.getBoundingClientRect());
    return {area: game.width * game.height, left: Math.min(...keys.map((one) => one.left)), right: innerWidth - Math.max(...keys.map((one) => one.right)), low: Math.min(...keys.map((one) => one.height)),
        top: Math.min(...keys.map((one) => one.top)), bottom: innerHeight - Math.max(...keys.map((one) => one.bottom)),
        over: keys.filter((one) => one.left < game.right && one.right > game.left && one.top < game.bottom && one.bottom > game.top).length}; })()"""


def test_a_phone_on_its_side(phone):
    if not phone.evaluate("matchMedia('(pointer: coarse)').matches"):
        pytest.skip("this browser does not imitate a phone")
    phone.set_viewport_size({"width": 360, "height": 800})
    phone.start(MANY_KEYS + "\nprint(input('nome? '))\nwhile pygame.event.wait().type != pygame.QUIT: pass")
    phone.wait_for_selector("#pad button", state="visible", timeout=60000)
    upright = phone.evaluate(PLACES)
    for width, larger in ((740, 1.2), (800, 1.5)):
        phone.set_viewport_size({"width": width, "height": 360})
        phone.until("byId('terminal').offsetHeight === 0")
        time.sleep(0.3)
        now = phone.evaluate(PLACES)
        assert now["over"] == 0 and now["area"] > larger * upright["area"], (now, upright)     # the keys never cover the game
        assert min(now["left"], now["right"]) >= 28 and now["bottom"] >= 20 and now["top"] > 32 and now["low"] >= 40, now
    # The terminal comes back to answer an input(), and after the end.
    phone.click("#screen-close")
    phone.until("byId('terminal').offsetHeight > 0 && termText.data.includes('nome?')")
    phone.evaluate("typedLine.type('Ana\\n')")
    phone.until("byId('terminal').offsetHeight === 0 && termText.data.includes('Ana')")
    phone.set_viewport_size({"width": 360, "height": 800})
    phone.until("byId('terminal').offsetHeight > 0")
    phone.set_viewport_size({"width": 800, "height": 360})
    phone.click("#screen-close")
    phone.finish()
    assert phone.evaluate("byId('terminal').offsetHeight > 0 && document.querySelectorAll('#pad button').length === 0")


def test_a_tall_game_gets_lower_keys(phone):
    if not phone.evaluate("matchMedia('(pointer: coarse)').matches"):
        pytest.skip("this browser does not imitate a phone")
    phone.start(MANY_KEYS.replace("(320, 200)", "(300, 600)"))
    phone.wait_for_selector("#pad.pad-low button", state="visible", timeout=60000)
    assert phone.evaluate(PLACES)["over"] == 0


FIGURE = """import matplotlib.pyplot as plt
figure, axes = plt.subplots(); axes.set_title('t', loc='left')
figure.canvas.mpl_connect('key_press_event', lambda event: print('tecla', event.key) if event.key in ('left', 'right', 'r') else None)
plt.show()"""


def test_buttons_of_matplotlib(phone):
    if not phone.evaluate("matchMedia('(pointer: coarse)').matches"):
        pytest.skip("this browser does not imitate a phone")
    phone.start(FIGURE)
    phone.until("document.querySelectorAll('#pad button').length === 1", 90)
    button = phone.locator("#pad button[aria-label=KeyR]")
    button.dispatch_event("pointerdown", {"pointerId": 1})
    button.dispatch_event("pointerup", {"pointerId": 1})
    phone.until("termText.data.includes('tecla r')", 20)
    # The buttons hide while the keyboard of the phone is open, and the next program does not inherit them.
    phone.click("#screen-keyboard")
    phone.until("byId('pad').offsetHeight === 0")
    phone.click("#screen-close")
    phone.finish()
    phone.click("#back")
    phone.start("import turtle\nturtle.onscreenclick(print)\nprint('pronto')\nturtle.mainloop()")
    phone.until("!byId('screen').hidden && termText.data.includes('pronto')", 60)
    assert phone.evaluate("document.querySelectorAll('#pad button').length") == 0


def test_the_installation_notice_stays_in_the_editor(browser, server):
    context = browser.new_context(user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) Safari/605.1.15", viewport={"width": 390, "height": 660})
    page = Page(context.new_page(), server.address)
    page.until("!byId('install').hidden", 10)
    assert "Adicionar à Tela de Início" in page.inner_text("#install")
    page.run("print(1)")
    assert not page.is_visible("#install")
    page.click("#back")
    page.click("#install button")
    page.reload()
    page.wait_for_selector("#editor-view", state="visible")
    assert not page.is_visible("#install") and not page.errors
    context.close()


def test_the_installation_notice_is_easy_to_read(page):
    page.evaluate("dispatchEvent(new Event('beforeinstallprompt', {cancelable: true}))")
    text, close, button = (page.locator(f"#install {one}").bounding_box() for one in ("span", ".header-btn", ".btn"))
    assert text["width"] > 250 and text["y"] + text["height"] <= button["y"] and close["y"] < button["y"]


def test_a_program_cannot_reach_other_places(page):
    """Programs received from someone else must not send the student's files anywhere, nor change PyPAM."""
    output = page.run("""import js
from pyodide.code import run_js
for name in ('indexedDB', 'caches', 'BroadcastChannel', 'WebSocket', 'Worker'):
    print(name, hasattr(js, name))
print('XMLHttpRequest')
for address in ('https://example.com/', 'http://127.0.0.1:1/'):
    try:
        run_js(f"(() => {{ const r = new XMLHttpRequest(); r.open('GET', '{address}', false); r.send(); return r.status; }})()"); print('SAIU')
    except Exception as error: print('bloqueado')
try:
    run_js("importScripts('https://example.com/x.js')"); print('SAIU')
except Exception as error: print('bloqueado')
import urllib.request
try: urllib.request.urlopen('https://example.com/', timeout=3); print('SAIU')
except Exception as error: print('bloqueado')
""")
    assert output.count("True") == 0 and output.count("bloqueado") == 4 and "SAIU" not in output, output


def test_messages_of_a_program_cannot_break_the_page(page):
    page.run("""import js, json
from pyodide.code import run_js
run_js("postMessage({type: 'file', name: '../../x', data: new Uint8Array(1)}); postMessage({type: 'file', name: '.oculto', data: 5}); postMessage({type: 'title', title: '<img src=x onerror=alert(1)>'}); postMessage(null)")
print('fim')""")
    assert page.files() == ["programa.py"] and not page.dialogs


def test_without_internet(browser):
    server = Server()
    context = browser.new_context()
    page = Page(context.new_page(), server.address)
    page.until("document.documentElement.dataset.offline === 'ready'")
    server.broken = True
    assert "Não foi possível baixar numpy" in page.run("import numpy")
    server.broken = False
    page.click("#back")
    assert "[1 2]" in page.run("import numpy as np\nprint(np.array([1, 2]))")
    server.stop()
    page.close()
    page = Page(context.new_page(), server.address)
    assert "[3 4]" in page.run("import numpy as np\nprint(np.array([3, 4]))")
    page.click("#replay")
    page.until("!!replay?.drawn")
    page.click("#replay-back")
    page.click("#back")
    output = page.run("import sympy")
    assert "Não foi possível baixar sympy" in output and "Conecte-se à internet" in output
    assert not page.errors
    context.close()


@pytest.mark.skipif(KIND != "chromium", reason="one browser is enough")
def test_a_new_version_enters_when_the_page_opens(browser, tmp_path):
    import shutil
    site = tmp_path / "site"
    shutil.copytree(serve.SITE, site, ignore=shutil.ignore_patterns("*.whl", "*.gz"))
    server, context = Server(site), browser.new_context()
    page = Page(context.new_page(), server.address)
    page.until("document.documentElement.dataset.offline === 'ready'")
    page.reload()
    page.until("!!navigator.serviceWorker.controller")
    index, worker = (site / "index.html").read_text(), (site / "sw.js").read_text()
    files = json.loads(worker.split("const FILES = ", 1)[1].split(";", 1)[0])
    (site / "index.html").write_text(index.replace("<title>", "<title>Novo "))
    (site / "sw.js").write_text(worker.replace(files["index.html"], "0" * 16))
    server.requests.clear()
    page.reload()
    page.until("navigator.serviceWorker.getRegistration().then((one) => !!one.waiting)")
    assert [path for path in server.requests if "sw.js" not in path] == ["/index.html"]     # only what changed
    page.reload()
    page.until("document.title.startsWith('Novo')")
    context.close()
    server.stop()
