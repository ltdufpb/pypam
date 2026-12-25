"""Text programs must behave exactly as when Python runs them directly.

Each program runs twice: in a terminal of this computer, with plain Python, and with the Python of the browser.
The terminal and the exit code must match.
"""

import os
import pty
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import pytest

PLAIN = shutil.which("python3.14") or sys.executable

# name: (program, what is typed, text that appears before typing)
PROGRAMS = {
    "asyncio": ("import asyncio\nasync def f(n):\n    await asyncio.sleep(n / 50)\n    print('fim', n)\n    return n * 2\n"
                "async def main():\n    print(await asyncio.gather(f(3), f(1), f(2)))\n    print(await asyncio.to_thread(sum, [1, 2]))\n"
                "    try:\n        await asyncio.wait_for(asyncio.sleep(9), 0.02)\n    except TimeoutError:\n        print('demorou')\n"
                "asyncio.run(main())\nasyncio.run(f(0))", "", None),
    "input": ("nome = input('Nome: ')\nidade = int(input('Idade: '))\nprint(f'{nome} tem {idade}')", "José\n20\n", "Nome:"),
    "conversion_error": ("int(input('N: '))", "abc\n", "N:"),
    "loop_until": ("while (x := input('> ')) != 'sair':\n    print(x.upper())", "a\nção\nsair\n", ">"),
    "correction": ("print(repr(input('? ')))", "abd\x7fc\n", "?"),
    "empty_line": ("print(repr(input()), repr(input('')))\nprint('fim')", "\n\n", None),
    "end_of_input": ("try:\n    input('? ')\nexcept EOFError:\n    print('acabou')\ninput()", "\x04\x04", "?"),
    "stdin": ("import sys\nprint('?\\n', end='')\nprint(repr(sys.stdin.readline()))\nfor line in sys.stdin:\n    print(line.strip()[::-1])", "um\ndois\ntrês\n\x04", "?"),
    "interrupt": ("def f():\n    input('? ')\nf()", "\x03", "?"),
    "interrupt_handled": ("try:\n    input('? ')\nexcept KeyboardInterrupt:\n    print('parou')", "\x03", "?"),
    "interrupt_loop": ("print('?\\n', end='')\nwhile True:\n    pass", "\x03", "?"),
    "print": ("import sys\nprint(1, 2, sep='-', end='')\nprint()\nprint('a\\tb\\rc')\nprint('é 漢 😀')\nsys.stdout.write('x')\nprint('erro', file=sys.stderr)\nprint([1.0, None], {'a': 1})", "", None),
    "progress": ("import time\nfor i in range(3):\n    print(f'\\r{i}', end='', flush=True)\n    time.sleep(0.05)\nprint()", "", None),
    "long_output": ("for i in range(3000):\n    print(i, 'ção')", "", None),
    "main": ("def main():\n    print(__name__, __file__, __doc__)\nif __name__ == '__main__':\n    main()", "", None),
    "names": ("print(sorted(n for n in dir() if n != '__annotations__'))\nx = 1\nprint(globals()['x'], __import__ is not None)", "", None),
    "argv": ("import sys, os\nprint(sys.argv, os.getcwd(), sys.path[0], sorted(os.listdir()))", "", None),
    "exit": ("print('a')\nexit()", "", None),
    "exit_message": ("import sys\nsys.exit('mensagem')", "", None),
    "exit_code": ("import sys\nsys.exit(7)", "", None),
    "atexit": ("import atexit, threading, time\natexit.register(print, 'tchau')\nthreading.Thread(target=lambda: (time.sleep(0.2), print('t'))).start()\nprint('fim')", "", None),
    "error": ("def f(x):\n    return x['a']\nprint('antes')\nf({})", "", None),
    "chained_error": ("class E(Exception):\n    pass\ntry:\n    1 / 0\nexcept ZeroDivisionError as error:\n    raise E('x') from error", "", None),
    "error_group": ("raise ExceptionGroup('g', [ValueError(1), TypeError('a')])", "", None),
    "recursion": ("def f(n):\n    return f(n + 1)\nf(0)", "", None),
    "syntax_error": ("print('a')\nif True\n    pass", "", None),
    "indentation_error": ("def f():\nreturn 1", "", None),
    "name_suggestion": ("valor = 1\nprint(valro)", "", None),
    "assert": ("assert 1 == 2, 'diferentes'", "", None),
    "thread_error": ("import threading\nt = threading.Thread(target=lambda: 1 / 0, name='t')\nt.start()\nt.join()\nprint('fim')", "", None),
    "warning": ("import warnings\nwarnings.warn('cuidado')\nprint('é' is 1)", "", None),
    "pickle": ("import pickle\nfrom dataclasses import dataclass\n@dataclass\nclass P:\n    x: int\nprint(pickle.loads(pickle.dumps(P(1))))", "", None),
    "help": ("def f():\n    'Documentação'\nhelp(f)", "", None),
}


# Without threads, which the browser does not have.
WITHOUT_THREADS = {"atexit": "import atexit\natexit.register(print, 'tchau')\nprint('fim')"}
THREADS = {"thread_error"}


def plain(code, typed, after):
    """The terminal and the exit code of plain Python."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "programa.py")
        with open(path, "w") as file:
            file.write(code)
        process, terminal = pty.fork()
        if not process:
            os.chdir(folder)
            os.environ.update(TERM="dumb", PYTHON_COLORS="0", PAGER="cat", PYTHONDONTWRITEBYTECODE="1", PYTHON_BASIC_REPL="1")
            os.execv(PLAIN, [PLAIN, "-u", path])
        output, limit = b"", time.monotonic() + 20
        while time.monotonic() < limit:
            if typed and (not after or after.encode() in output):
                time.sleep(0.2)
                os.write(terminal, typed.encode())
                typed = ""
            if select.select([terminal], [], [], 0.05)[0]:
                try:
                    data = os.read(terminal, 65536)
                except OSError:
                    break
                if not data:
                    break
                output += data
        else:
            os.kill(process, signal.SIGKILL)
        status = os.waitpid(process, 0)[1]
        text = output.decode(errors="replace").replace("\r\n", "\n").replace(folder, "/app")
        return text, os.waitstatus_to_exitcode(status)


def shown(text):
    """The text as the page shows it: a Backspace erases the previous character."""
    text = text.replace("\b \b", "\b").replace("^D\b\b", "")
    while "\b" in text:
        text = re.sub("[^\x08]\x08|^\x08", "", text, count=1)
    # The line where Ctrl+C arrives, in a loop of two lines, is a matter of luck.
    return re.sub(r"line \d, in <module>\n( +pass\n| +while True:\n( +\^+\n)?)(?=KeyboardInterrupt)", "", text.replace("\r", ""))


@pytest.mark.parametrize("name", [name for name in PROGRAMS if name not in THREADS])
def test_the_same_as_plain_python(run, name):
    code, typed, after = PROGRAMS[name]
    code = WITHOUT_THREADS.get(name, code)
    result = run(code, [{"after": after, "message": None if after else "reading", "type": typed}] if typed else [])
    text, status = plain(code, typed, after)
    assert shown(result["output"]) == shown(text)
    assert result["code"] == (130 if status == -signal.SIGINT else status)


def test_threads_are_refused_with_an_explanation(run):
    result = run("import threading\nthreading.Thread(target=print).start()")
    assert "não executa threads" in result["output"] and result["code"] == 1


def test_lines_typed_are_reported(run):
    result = run("input('a')\ninput()", [{"after": "a", "type": "um\ndois\n"}])
    assert result["inputs"] == ["um", "dois"]


def test_random_numbers_follow_the_seed(run):
    first, second = run("import random\nprint(random.random())", seed=5), run("import random\nprint(random.random())", seed=5)
    assert first["output"] == second["output"]


def test_files_are_read_and_saved(run):
    result = run("import os\nprint(open('d.txt').read(), sorted(os.listdir()), os.getcwd())\nopen('novo.txt', 'w').write('oi')\nos.mkdir('p')\nopen('p/x.bin', 'wb').write(b'\\x00')",
                 name="jogo/main.py", files={"jogo/d.txt": "dado", "outro.txt": "x"})
    assert result["output"] == "dado ['d.txt', 'main.py'] /app/jogo\n"
    assert result["files"] == {"jogo/novo.txt": b"oi", "jogo/p/x.bin": b"\0"}


def test_own_modules(run):
    result = run("import ajuda\nfrom pacote import outro\nprint(ajuda.x, outro.y)", files={"ajuda.py": "x = 1", "pacote/__init__.py": "", "pacote/outro.py": "y = 2", "imports.py": "erro"})
    assert result["output"] == "1 2\n"


def test_stopping_saves_the_files(run):
    result = run("open('a.txt', 'w').write('1')\nprint('pronto')\nwhile True: pass", [{"after": "pronto", "stop": True}])
    assert result["files"] == {"a.txt": b"1"} and result["code"] == 143 and result["output"] == "pronto\n"


def test_an_endless_print_can_be_interrupted(run):
    result = run("while True: print('x' * 200)", [{"after": "xxx", "type": "\x03"}])
    assert result["code"] == 130 and result["output"].rstrip().endswith("KeyboardInterrupt")


def test_memory_has_a_limit(run):
    result = run("a = []\ntry:\n    while True: a.append(bytearray(10_000_000))\nexcept MemoryError:\n    size = len(a) * 10\n    del a\n    print(size)\n"
                 "import numpy\nprint(numpy.ones(1000).sum())")
    size, total = result["output"].split()
    assert 700 < int(size) < 1074 and total == "1000.0"
