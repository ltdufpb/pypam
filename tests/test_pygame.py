"""pygame in the browser: the fast drawing functions, events, timers and sound."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def key(type, code, name, number):
    return {"type": type, "code": code, "key": name, "keyCode": number, "which": number, "charCode": 0, "location": 0}


def mouse(type, x=0, y=0, dx=0, dy=0, button=0, buttons=0, **more):
    return {"type": type, "clientX": x, "clientY": y, "movementX": dx, "movementY": dy, "screenX": x, "screenY": y, "button": button, "buttons": buttons, **more}


def test_fast_drawing_gives_the_same_colors(run):
    code = (HERE / "draw_everything.py").read_text()
    with ThreadPoolExecutor() as pool:
        slow, fast = pool.map(lambda slow: run(code, slow=slow, seconds=90), (True, False))
    slow, fast = slow["output"].splitlines(), fast["output"].splitlines()
    assert slow[-1] == fast[-1] == "total 26152"
    different = [(a, b) for a, b in zip(slow, fast) if a != b]
    assert not different, different[:10]


def test_fast_drawing_is_connected(run):
    code = """import pygame, time
pygame.init()
screen = pygame.display.set_mode((1600, 900))
image = pygame.Surface((1600, 450), pygame.SRCALPHA)
image.fill((10, 20, 30, 120))
start = time.perf_counter()
for _ in range(10): screen.blit(image, (0, 0))
print('time', time.perf_counter() - start)"""
    slow, fast = (float(run(code, slow=slow)["output"].split()[-1]) for slow in (True, False))
    assert fast * 5 < slow


EVENTS = """import pygame
pygame.init()
screen = pygame.display.set_mode((320, 200))
pygame.event.get()
print('pronto')
running = True
while running:
    event = pygame.event.wait()
    if event.type in (pygame.KEYDOWN, pygame.KEYUP):
        print(event.type == pygame.KEYDOWN, pygame.key.name(event.key), event.key == pygame.K_w and event.unicode)
        running = event.key != pygame.K_ESCAPE
    elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        print(pygame.event.event_name(event.type), event.pos, event.dict.get('button') or (event.rel, event.buttons))
    elif event.type == pygame.MOUSEWHEEL:
        print('wheel', event.y)
    elif event.type == pygame.TEXTINPUT:
        print('text', event.text)
"""


def test_keyboard_and_mouse(run):
    events = [key("keydown", "KeyW", "w", 87), {**key("keypress", "KeyW", "w", 119), "charCode": 119}, key("keyup", "KeyW", "w", 87),
              key("keydown", "ArrowLeft", "ArrowLeft", 37),
              mouse("mousemove", 50, 60, 5, 6), mouse("mousedown", 50, 60, buttons=1), mouse("mousemove", 70, 65, 20, 5, buttons=1), mouse("mouseup", 70, 65),
              mouse("wheel", 70, 65, deltaX=0, deltaY=-100, deltaZ=0, deltaMode=0), key("keydown", "Escape", "Escape", 27)]
    result = run(EVENTS, [{"after": "pronto", "events": events}])
    assert result["output"].splitlines()[1:] == [
        "True w w", "text w", "False w w", "True left False",
        "MouseMotion (50, 60) ((0, 0), (0, 0, 0))", "MouseButtonDown (50, 60) 1",
        "MouseMotion (70, 65) ((20, 5), (1, 0, 0))", "MouseButtonUp (70, 65) 1",
        "MouseButtonDown (70, 65) 4", "MouseButtonUp (70, 65) 4", "wheel 1", "True escape False"]
    assert result["code"] == 0


def test_captured_mouse(run):
    code = """import pygame
pygame.init(); pygame.display.set_mode((320, 200)); pygame.mouse.set_visible(False); pygame.event.set_grab(True); print('pronto')
pygame.mouse.set_pos((160, 100)); pygame.mouse.get_rel(); total = 0
while total < 550:
    pygame.event.get(); total += pygame.mouse.get_rel()[0]; pygame.time.wait(5)
print(total)"""
    result = run(code, [{"after": "pronto", "events": [{"type": "lockchange", "locked": True}] + [mouse("mousemove", dx=100)] * 5 + [mouse("mousemove", dx=77)]}])
    assert {"type": "lock", "locked": True} in result["messages"]
    assert result["output"].split()[-1] == "577"


def test_timers_clock_and_waiting(run):
    code = """import pygame, time
pygame.init(); pygame.display.set_mode((100, 100)); start = time.time()
pygame.time.set_timer(pygame.USEREVENT, 50); pygame.time.set_timer(pygame.USEREVENT + 1, 20, 3)
count = {pygame.USEREVENT: 0, pygame.USEREVENT + 1: 0}
while time.time() - start < 1:
    event = pygame.event.wait(100)
    if event.type in count: count[event.type] += 1
print(count[pygame.USEREVENT] in range(17, 21), count[pygame.USEREVENT + 1])
clock = pygame.time.Clock()
for _ in range(30): clock.tick(50)
print(45 < clock.get_fps() < 55)
pygame.time.set_timer(pygame.USEREVENT, 0); pygame.event.clear()
print(pygame.event.wait(30).type == pygame.NOEVENT)"""
    assert run(code)["output"].split() == ["True", "3", "True", "True"]


def test_sound(run):
    code = """import pygame, array, math
pygame.mixer.init(); print(pygame.mixer.get_init()[0])
tone = pygame.mixer.Sound(buffer=array.array('h', [int(9000 * math.sin(i / 10)) for i in range(44100)]))
channel = tone.play(); pygame.time.wait(100); print(channel.get_busy(), round(tone.get_length(), 2))"""
    result = run(code)
    assert result["output"].split() == ["44100", "True", "0.5"] and {"type": "sound"} in result["messages"]


def test_closing_the_window(run):
    code = """import pygame
pygame.init(); pygame.display.set_mode((100, 100)); pygame.event.get(); print('pronto')
while pygame.event.wait().type != pygame.QUIT: pass
print('fim')"""
    assert run(code, [{"after": "pronto", "events": [{"type": "close"}]}])["output"] == "pronto\nfim\n"


def test_other_images_fonts_and_clipboard(run):
    import io
    from PIL import Image
    data = io.BytesIO()
    Image.new("RGBA", (4, 3), (10, 20, 30, 128)).save(data, "WEBP", lossless=True)
    code = """import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
import pygame, pygame.freetype
pygame.init()
print(pygame.image.load('a.webp').get_at((0, 0)), pygame.image.load(open('a.webp', 'rb')).get_size())
print(pygame.font.SysFont('Arial', 20).size('a')[0] > 5, pygame.freetype.Font(None, 20).get_rect('a').width > 5)
pygame.scrap.put_text('ação'); print(pygame.scrap.get_text(), pygame.joystick.get_count())
try: pygame.image.load('a.txt')
except pygame.error as error: print(error)"""
    result = run(code, files={"a.webp": data.getvalue(), "a.txt": "x"})
    assert not any(message["type"] == "missing" for message in result["messages"])
    assert result["output"].splitlines() == ["Color(10, 20, 30, 128) (4, 3)", "True True", "ação 0", "Unsupported image format"]


def test_game_controllers(run):
    code = """import pygame
pygame.init(); pygame.display.set_mode((100, 100)); print('pronto')
while True:
    event = pygame.event.wait()
    if event.type == pygame.JOYDEVICEADDED: stick = pygame.joystick.Joystick(event.device_index); print(stick.get_numaxes(), stick.get_numbuttons())
    if event.type == pygame.JOYBUTTONDOWN: print('botão', event.button, round(stick.get_axis(0), 2))
    if event.type == pygame.JOYDEVICEREMOVED: break
print('fim')"""
    pad = {"index": 0, "id": "Controle", "mapping": "", "connected": True, "axes": [0, 0], "buttons": [0, 0, 0]}
    events = [{"type": "gamepads", "pads": pads} for pads in ([pad], [{**pad, "axes": [0.5, 0], "buttons": [0, 1, 0]}], [])]
    result = run(code, [{"after": "pronto", "events": events[:1]}, {"after": "2 3", "events": events[1:2]}, {"after": "botão", "events": events[2:]}])
    assert result["output"] == "pronto\n2 3\nbotão 1 0.5\nfim\n"


def test_opengl_is_refused_with_an_explanation(run):
    assert "não tem OpenGL" in run("import pygame\npygame.display.set_mode((9, 9), pygame.OPENGL)")["output"]


def test_keys_for_the_buttons_of_phones(run):
    result = run("import pygame, jogador\npygame.display.set_mode((9, 9))\npygame.K_SPACE", files={"jogador.py": "import pygame\npygame.K_a, pygame.K_d  # pygame.K_LEFT"})
    assert {"type": "keys", "keys": ["SPACE", "a", "d"]} in result["messages"]
    # Letters that do the same as the arrows need no buttons, unless one of them does something else.
    start = "import pygame\npygame.display.set_mode((9, 9))\nkeys = pygame.key.get_pressed()\nkeys[pygame.K_LEFT] or keys[pygame.K_a]\n0 in (pygame.K_RIGHT, pygame.K_d)\n"
    for more, expected in (("", ["LEFT", "RIGHT"]), ("keys[pygame.K_UP]\nkeys[pygame.K_w]", ["LEFT", "RIGHT", "UP", "a", "d", "w"])):
        assert {"type": "keys", "keys": expected} in run(start + more)["messages"]
    result = run("import pygame\npygame.display.set_mode((9, 9))\nALL = [pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d]")
    assert {"type": "keys", "keys": ["LEFT", "RIGHT", "a", "d"]} in result["messages"]
    result = run("import pygame\npygame.display.set_mode((9, 9))\nkey = pygame.K_2\nprint(pygame.K_1 <= key <= pygame.K_4)")
    assert {"type": "keys", "keys": ["1", "2", "3", "4"]} in result["messages"]
