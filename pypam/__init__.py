"""PyPAM, an online Python editor for students.

app.py        pages, login and administration, and the two routes that run programs
execution.py  runs a program, or records it, in a container of its own (rootless Podman)
safety.py     refuses forbidden operations before a program runs, and chooses its image
auth.py       passwords, credential files and protection against repeated logins
config.py     settings and limits
web/          what the browser receives

What runs inside the containers is in the folder sandbox/, beside this one.
"""
