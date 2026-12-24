"""Text programs must behave exactly as when Python runs them directly.

Each program runs twice in the same kind of container and terminal: with plain `python3`, as
PyPAM did before it had a runner, and with the runner. The terminal and the exit code must match.
"""

import pytest

from pypam import execution

PLAIN = ("import os, sys\nsys.path.insert(0, '/sandbox')\nimport channel\nrequest = channel.Channel().receive('/app')\n"
         "os.chdir('/app')\nos.execv('/usr/local/bin/python3', ['python3', '-u', '/app/' + request['name']])")

# name: (program, what is typed, text that appears before typing)
PROGRAMS = {
    "input": ("nome = input('Nome: ')\nidade = int(input('Idade: '))\nprint(f'{nome} tem {idade}')", "José\n20\n", "Nome:"),
    "conversion_error": ("int(input('N: '))", "abc\n", "N:"),
    "loop_until": ("while (x := input('> ')) != 'sair':\n    print(x.upper())", "a\nção\nsair\n", ">"),
    "correction": ("print(repr(input('? ')))", "abd\x7fc\n", "?"),
    "empty_line": ("print(repr(input()), repr(input('')))\nprint('fim')", "\n\n", None),
    "end_of_input": ("try:\n    input('? ')\nexcept EOFError:\n    print('acabou')\ninput()", "\x04\x04", "?"),
    "stdin": ("import sys\nprint('?')\nprint(repr(sys.stdin.readline()))\nfor line in sys.stdin:\n    print(line.strip()[::-1])", "um\ndois\ntrês\n\x04", "?"),
    "interrupt": ("def f():\n    input('? ')\nf()", "\x03", "?"),
    "interrupt_handled": ("try:\n    input('? ')\nexcept KeyboardInterrupt:\n    print('parou')", "\x03", "?"),
    "interrupt_loop": ("print('?')\nwhile True:\n    pass", "\x03", "?"),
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


@pytest.mark.parametrize("name", PROGRAMS)
def test_the_same_as_plain_python(run, monkeypatch, name):
    code, typed, after = PROGRAMS[name]
    new = run(code, [typed] if typed else [], after=after)

    original = execution.podman().containers
    create = original.create
    monkeypatch.setattr(original, "create", lambda *a, **o: create(*a, **{**o, "command": ["python3", "-u", "-c", PLAIN]}))
    monkeypatch.setattr(type(execution.podman()), "containers", original)
    plain = run(code, [typed] if typed else [], after=after)
    assert (new.output, new.code) == (plain.output, plain.code)
