# PyPAM 2 - Python on the student's device

An online Python editor, made first for phones, where the programs run **in the browser of the student**. After the first visit it also works without internet, from an icon on the home screen. There is no login, and no program ever runs on the server.

- **Real Python** 3.14, by [Pyodide](https://pyodide.org), with `input()`, Ctrl+C, files and folders.
- **Games and windows**: pygame, turtle, tkinter and matplotlib, with mouse, touch, keyboard and sound. Programs are not changed: a normal `while True:` works.
- **Scientific packages**, downloaded when they are first used: NumPy, SciPy, pandas, scikit-learn, scikit-image, statsmodels, SymPy, matplotlib and Pillow.
- **Step-by-step view** of the last execution, by [python-program-visualizer](https://github.com/ltdufpb/python-program-visualizer).
- **Files stay on the device**, in the browser, up to 100 MB. ZIP files and folders can be sent and downloaded.

PyPAM 1, which runs the programs on the server and has login, is on the branch `main`.

## 💻 Running on your computer

You need `python3` and `make`.

```bash
make run     # creates site/ and opens it at http://localhost:8000
make setup   # tools for the tests: only once
make test    # all the tests (they also need Node 24 and Chromium)
```

The first `make run` downloads Pyodide and the packages, about 80 MB, and checks each file. Later ones use what is in `cache/`.

`BROWSER=firefox .venv/bin/pytest tests/test_page.py` tests the page in another browser, after `.venv/bin/playwright install firefox`.

## 📦 Adding packages

Add the name to `PACKAGES` in `build.py`, if [Pyodide has it](https://pyodide.org/en/stable/usage/packages-in-pyodide.html), and run `make site`. Its dependencies come along.

## 🗂️ Organization

| | |
| :--- | :--- |
| `build.py` | creates `site/`, which is all that gets published |
| `web/` | the page |
| `web/worker.js`, `python.js`, `channel.js` | Python runs in another thread, and talks to the page through shared memory |
| `web/dom.js`, `screen.js`, `sound.js` | pygame: its real code draws on an imitation of a page, and the frames, events and sound go through the shared memory |
| `native/blit.c`, `web/fast_blit.js` | makes the drawing of transparent images faster |
| `python/tkinter/`, `web/drawing.js` | tkinter written again, to draw in the page; turtle is the one from Python, over it |
| `python/figure_window.py` | figures of matplotlib |
| `web/sw.js`, `install.js` | use without internet, and installation |
| `serve.py`, `nginx/` | the same headers, for this computer and for the server |

## ⚠️ What does not work

- Threads and processes, games over the network, the camera, and 3D through OpenGL. Browsers do not allow them here.
- The step-by-step view of pygame programs.
- Some rarely used parts of tkinter. The error message says which one.
- On iPhones, the app on the home screen and Safari keep **separate files**. Install first, and then start working.

---

## 🚀 Publishing

PyPAM 2 needs **its own address**, such as `pypam2.example.com`. In the same address as PyPAM 1, a program could act as whoever is logged in there. It can be on the same server.

1. Point the address to the server, and open ports 80 and 443.
2. Put the site there, now and whenever there is a new version:
   ```bash
   make site
   rsync -a --delete --delay-updates site/ username@<HOST>:pypam2-site/
   ssh -t username@<HOST> 'sudo rsync -a --delete --delay-updates --chown=root:root --chmod=D755,F644 pypam2-site/ /var/www/pypam2/'
   ```
3. Only the first time, on the server, in a clone of this branch:
   ```bash
   cp cert.conf.example cert.conf
   nano cert.conf                  # DOMAIN and EMAIL
   sudo ./cert.sh install          # nginx, certificate and automatic renewal
   ```

HTTPS is not optional: without it, browsers do not allow shared memory nor the use without internet. `./cert.sh help` shows the other commands. The names of the files that it creates end in `pypam2`, so that they do not touch those of PyPAM 1.

Students receive a new version the next time they open PyPAM 2 with internet, and it starts working at the opening after that. Only the files that changed are downloaded.

## 🔒 Security

- Programs run inside the browser's own protection, on the device of the student. The server only delivers files.
- A program received from someone else cannot send files anywhere: the page and Python only connect to the address of PyPAM 2, and nothing there accepts data. The program does not reach the storage of the browser either.
- What a program sends to the page is checked before it is used.
- `build.py` accepts only the exact versions it knows, by their SHA-256.

## 🙏 Credits

[Pyodide](https://pyodide.org) (MPL 2.0), [pygame-ce](https://pyga.me) (LGPL), [CodeMirror](https://codemirror.net) (MIT), `turtle.py` from [Python](https://www.python.org) (PSF License), and python-program-visualizer (MIT), which gives its own credits.
