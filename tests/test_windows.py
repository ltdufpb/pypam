"""turtle, tkinter and matplotlib: windows that react to the mouse and the keyboard."""

from pathlib import Path

import pytest


def mouse(type, x, y, button=0, **more):
    return {"type": type, "clientX": x, "clientY": y, "button": button, **more}


def click(x, y, button=0):
    return [mouse("mousemove", x, y), mouse("mousedown", x, y, button), mouse("mouseup", x, y, button)]


def drag(*places):
    return [mouse("mousemove", *places[0]), mouse("mousedown", *places[0]), *(mouse("mousemove", *place) for place in places[1:]), mouse("mouseup", *places[-1])]


def keys(*names, **more):
    return [{"type": type, "key": name, "keyCode": 0, **more} for name in names for type in ("keydown", "keyup")]


START = """import tkinter as tk
root = tk.Tk()
def ready(*widgets):
    root.update()
    print('pronto')
"""


def lines(result):
    assert result["code"] == 0, result["output"]
    return result["output"].split("pronto\n", 1)[1].splitlines()


def test_buttons_and_entries(run):
    result = run(START + """
entry = tk.Entry(root); entry.place(x=0, y=0, width=200, height=30)
tk.Button(root, text='ok', command=lambda: print('clicou', entry.get())).place(x=0, y=50, width=100, height=30)
tk.Button(root, text='sair', command=root.destroy).place(x=0, y=100, width=100, height=30)
root.geometry('300x200')
ready(); root.mainloop(); print('fim')""", [{"after": "pronto", "events": click(20, 10) + keys(*"Olá!", "Backspace", "ArrowLeft", "x") + click(20, 60) + click(20, 110)}])
    assert lines(result) == ["clicou Olxá", "fim"]


def test_drags_wheel_and_keys(run):
    result = run(START + """
canvas = tk.Canvas(root, width=300, height=200, highlightthickness=0); canvas.pack()
for name in ('<Button-1>', '<B1-Motion>', '<ButtonRelease-1>', '<Double-Button-1>', '<Button-3>', '<MouseWheel>'):
    canvas.bind(name, lambda event, name=name: print(name, event.x, event.y, event.num, event.delta))
root.bind('<Key>', lambda event: print('key', event.keysym, repr(event.char)))
root.bind('<Up>', lambda event: print('up'))
root.bind('<Control-s>', lambda event: print('control s'))
root.bind('<KeyRelease-a>', lambda event: print('released a'))
root.bind('<Escape>', lambda event: root.destroy())
ready(); root.mainloop()""", [{"after": "pronto", "events": drag((10, 10), (30, 40), (50, 60)) + click(5, 5, 2) + click(80, 80) + click(80, 80)
                                + [mouse("wheel", 80, 80, deltaY=100)] + keys("ArrowUp", "a", " ", "Enter") + keys("s", ctrlKey=True) + keys("Escape")}])
    assert lines(result) == [
        "<Button-1> 10 10 1 0", "<B1-Motion> 30 40 ?? 0", "<B1-Motion> 50 60 ?? 0", "<ButtonRelease-1> 50 60 1 0", "<Button-3> 5 5 3 0",
        "<Button-1> 80 80 1 0", "<ButtonRelease-1> 80 80 1 0", "<Double-Button-1> 80 80 1 0", "<ButtonRelease-1> 80 80 1 0", "<MouseWheel> 80 80 ?? -120",
        "up", "key a 'a'", "released a", "key space ' '", "key Return '\\r'", "control s"]


def test_items_of_a_canvas(run):
    result = run(START + """
canvas = tk.Canvas(root, width=300, height=200, highlightthickness=0); canvas.pack()
a = canvas.create_rectangle(10, 10, 60, 60, fill='red', tags='peça'); b = canvas.create_oval(100, 100, 150, 150, fill='blue', tags=('peça', 'bola'))
canvas.tag_bind('peça', '<Button-1>', lambda event: print('clicou', canvas.gettags('current')))
canvas.tag_bind(b, '<Enter>', lambda event: print('entrou')); canvas.tag_bind(b, '<Leave>', lambda event: print('saiu'))
def move(event):
    canvas.coords(a, event.x - 25, event.y - 25, event.x + 25, event.y + 25)
canvas.tag_bind(a, '<B1-Motion>', move)
canvas.tag_bind(a, '<ButtonRelease-1>', lambda event: (print(canvas.coords(a)), root.after(50, root.quit)))
ready(); root.mainloop(); print(canvas.find_overlapping(195, 95, 205, 105), canvas.find_withtag('peça && bola'), canvas.bbox('all'))""",
                 [{"after": "pronto", "events": click(125, 125) + [mouse("mousemove", 101, 101)] + drag((30, 30), (100, 60), (200, 100))}])
    assert lines(result) == ["entrou", "clicou ('peça', 'bola', 'current')", "saiu", "clicou ('peça', 'current')", "[175.0, 75.0, 225.0, 125.0]", "(1,) (2,) (99, 74, 226, 151)"]


def test_values_menus_and_lists(run):
    result = run(START + """
root.geometry('400x300')
flag, choice = tk.IntVar(), tk.StringVar(value='a')
tk.Checkbutton(root, text='x', variable=flag, command=lambda: print('flag', flag.get()), anchor='w').place(x=0, y=0, width=100, height=30)
for i, name in enumerate('ab'):
    tk.Radiobutton(root, text=name, value=name, variable=choice, command=lambda: print('choice', choice.get()), anchor='w').place(x=0, y=40 + 30 * i, width=100, height=30)
scale = tk.Scale(root, from_=0, to=10, orient='horizontal', command=lambda value: print('scale', value)); scale.place(x=100, y=0, width=200)
box = tk.Listbox(root); box.place(x=100, y=100, width=100, height=100); box.insert('end', 'um', 'dois', 'três')
box.bind('<<ListboxSelect>>', lambda event: print('list', box.get(box.curselection())))
bar = tk.Menu(root); menu = tk.Menu(bar, tearoff=0); menu.add_command(label='Abrir', command=lambda: print('abrir')); menu.add_command(label='Sair', command=root.quit)
bar.add_cascade(label='Arquivo', menu=menu); root.config(menu=bar)
ready(); root.mainloop()""", [{"after": "pronto", "events": click(10, 40) + click(10, 110) + drag((120, 50), (300, 50)) + click(120, 145) + click(20, 10) + click(20, 40)
                                + click(20, 10) + click(20, 62)}])
    output = lines(result)
    assert output[:2] == ["flag 1", "choice b"] and output[-3:] == ["scale 10", "list dois", "abrir"]


def test_dialogs(run):
    result = run(START + """
from tkinter import messagebox, simpledialog
root.geometry('500x300'); ready()
print(simpledialog.askinteger('Idade', 'Quantos anos?', minvalue=0))
print(messagebox.askyesno('Certeza?', 'Continuar?'))
print(simpledialog.askstring('Nome', 'Qual?'))""", [{"after": "pronto", "events": keys(*"19", "Enter") + keys("Enter") + keys("Escape")}])
    assert lines(result) == ["19", "True", "None"]


def test_timers_variables_and_errors(run):
    result = run(START + """
value = tk.StringVar(); value.trace_add('write', lambda *_: print('mudou', value.get()))
label = tk.Label(root, textvariable=value); label.pack()
def tick(n):
    value.set(n)
    root.after(20, tick, n + 1) if n < 3 else root.after(20, lambda: 1 / 0)
tick(1); root.after(150, root.destroy); ready(); root.mainloop()""")
    assert result["output"].count("mudou") == 3 and "ZeroDivisionError" in result["output"] and "Exception in Tkinter callback" in result["output"] and result["code"] == 0


@pytest.mark.parametrize("code, message", [
    ("tk.Label(root, cor='red')", 'unknown option "-cor"'), ("tk.Label(root, bg='azul')", 'unknown color name "azul"'),
    ("a = tk.Label(root); a.pack(); tk.Label(root).grid()", "cannot use geometry manager grid inside . which already has slaves managed by pack"),
    ("tk.Frame(root).pack(side='meio')", 'bad side "meio"')])
def test_mistakes_give_the_errors_of_tk(run, code, message):
    result = run(START + code)
    assert result["code"] == 1 and message in result["output"]


@pytest.mark.parametrize("name", ["layout", "events"])
def test_the_same_as_real_tk(run, name):
    """tk/*.txt is what these programs print with Python 3.13 and Tk 8.6."""
    folder = Path(__file__).parent / "tk"
    assert run((folder / f"{name}.py").read_text(), seconds=30)["output"].splitlines() == (folder / f"{name}.txt").read_text().splitlines()


def test_text_widget(run):
    result = run(START + """
text = tk.Text(root, width=20, height=5, undo=True); text.pack(); text.insert('1.0', 'primeira linha\\nsegunda linha\\nfim')
text.tag_add('marca', '1.0', '1.8'); text.insert('1.3', 'XX'); print(text.tag_ranges('marca'), text.index('end'), text.index('2.0 lineend'), text.search('linha', '1.15'))
text.delete('2.0', '3.0'); print(repr(text.get('1.0', 'end')), text.index('end-1c')); text.edit_undo(); print(repr(text.get('2.0', '2.end')))
text.focus_set(); text.mark_set('insert', 'end'); ready(); text.bind('<F1>', lambda event: root.quit()); root.mainloop(); print(repr(text.get('3.0', 'end')))""",
                 [{"after": "pronto", "events": keys("!", "Enter", "z", "F1")}])
    assert result["output"].splitlines() == ["('1.0', '1.10') 4.0 2.13 2.8", "'priXXmeira linha\\nfim\\n' 2.3", "'segunda linha'", "pronto", "'fim!\\nz\\n'"]


def test_turtle_reacts(run):
    result = run("""import turtle
screen = turtle.Screen(); screen.setup(400, 400); t = turtle.Turtle(); t.speed(0)
screen.onkey(lambda: (t.forward(50), print('andou', t.pos())), 'Up'); screen.onkeypress(lambda: print('apertou'), 'a'); screen.listen()
screen.onclick(lambda x, y: (t.goto(x, y), print('foi', x, y))); t.ondrag(lambda x, y: print('arrastou', x, y))
screen.onkey(screen.bye, 'q'); print('pronto'); turtle.mainloop(); print('fim')""",
                 [{"after": "pronto", "events": keys("ArrowUp", "a") + click(300, 100) + keys("q")}])
    output = lines(result)
    assert len(output) == 4 and output[-1] == "fim" and "apertou" in output      # turtle attends to events while it walks
    walked, went = (next(line for line in output if line.startswith(word)) for word in ("andou", "foi"))
    assert walked.startswith("andou (50.00,0.00)") or walked == "andou (105.00,95.00)"
    assert all(abs(float(a) - b) <= 12 for a, b in zip(went.split()[1:], (100, 100)))


def test_a_drawing_that_only_shows_ends_by_itself(run):
    result = run("import turtle\nturtle.speed(0)\nfor _ in range(4): turtle.forward(50); turtle.left(90)\nturtle.done()\nprint('fim')")
    assert result["output"] == "fim\n" and any(message["type"] == "window" for message in result["messages"])


def test_matplotlib_and_pillow_pictures(run):
    result = run("import matplotlib.pyplot as plt\nplt.plot([1, 2])\nplt.show()\nplt.bar([1], [2])\nplt.show()\nfrom PIL import Image\nImage.new('RGB', (9, 9)).show()\nplt.savefig('a.png')")
    assert [picture["data"][:4] for picture in result["pictures"]] == [b"\\x89PNG".decode("unicode_escape").encode("latin-1")] * 3 and list(result["files"]) == ["a.png"], result["output"]


def test_matplotlib_reacts(run):
    result = run("""import matplotlib.pyplot as plt
from matplotlib.widgets import Button, Slider
figure, axes = plt.subplots(figsize=(4, 3), dpi=100)
figure.canvas.mpl_connect('button_press_event', lambda event: print('clicou', event.x, event.y, event.button))
figure.canvas.mpl_connect('key_press_event', lambda event: (print('tecla', event.key), plt.close() if event.key == 'q' else None))
slider = Slider(figure.add_axes([0, 0, 1, 0.2]), 'v', 0, 10); slider.on_changed(lambda value: print('valor', round(value, 1)))
print('pronto'); plt.show(); print('fim')""",
                 [{"message": "window", "events": click(100, 100) + click(200, 270) + keys("q")}], seconds=60)
    output = lines(result)
    assert output[0] == "clicou 100 200 1" and output[-2:] == ["tecla q", "fim"] and any(line.startswith("valor") for line in output), output


def test_matplotlib_animation(run):
    result = run("""import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
figure, axes = plt.subplots(figsize=(2, 2)); line, = axes.plot([0], [0]); frames = []
def update(i):
    frames.append(i); line.set_data([0, i], [0, i]); return line,
    
a = FuncAnimation(figure, update, frames=5, interval=20, repeat=False); plt.show(); print(frames[-1], 'fim')""", seconds=60)
    assert result["output"].endswith("4 fim\n"), result["output"]


def buttons(result):
    assert result["code"] == 0, result["output"]
    return [message["keys"] for message in result["messages"] if message["type"] == "keys"]


def test_keys_for_the_buttons_of_phones(run):
    """The keys come from what the program uses, whatever the library."""
    turtle = "import turtle\nscreen = turtle.Screen()\nscreen.onkey(print, 'Up'); screen.onkeypress(print, 'a'); screen.onkey(screen.bye, 'q'); screen.listen(); print('pronto')\nturtle.mainloop()"
    assert buttons(run(turtle, [{"after": "pronto", "events": keys("q")}]))[-1] == ["UP", "a", "q"]
    tkinter = START + "root.bind('<Left>', print); root.bind('<space>', print); root.bind('<Control-s>', print); root.bind('<Button-1>', print); root.bind('+', print)\n%sready(); root.destroy()"
    assert buttons(run(tkinter % ""))[-1] == ["LEFT", "PLUS", "SPACE"]
    more = "def key(event):\n    if event.keysym in ('Right', 'Return'): print('left', 'b')\nroot.bind('<Key>', key)\n"
    assert buttons(run(tkinter % more))[-1] == ["LEFT", "PLUS", "RETURN", "RIGHT", "SPACE"]
    assert buttons(run(START + "tk.Button(root, text='Up').pack(); ready(); root.destroy()")) == []


FIGURE = """import matplotlib.pyplot as plt
figure, axes = plt.subplots(figsize=(4, 3), dpi=80); axes.set_title('t', loc='left'); axes.plot([1, 2], color='g')
MOVES = {'up': 1, 'down': -1}
def move(name):
    if name in MOVES: print(MOVES[name])
def key(event):
    name = event.key or ''
    if name in list('123'): print(name)
    elif name.lower() == 'r': print('b' == 'c')
    move(name)
    if name == 'escape': plt.close()
figure.canvas.mpl_connect('%s', key); print('pronto'); plt.show()"""


def test_keys_of_matplotlib_for_the_buttons_of_phones(run):
    result = run(FIGURE % "key_press_event", [{"message": "window", "events": keys("ArrowUp", "2", "Escape")}], seconds=60)
    assert buttons(result) == [["1", "2", "3", "DOWN", "ESCAPE", "UP", "r"]] and lines(result) == ["1", "2"]
    result = run(FIGURE.replace("key(event):", "key(event):\n    plt.close(); return") % "button_press_event", [{"message": "window", "events": click(50, 50)}], seconds=60)
    assert buttons(result) == []        # the program does not receive the keyboard
