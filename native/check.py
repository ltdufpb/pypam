"""Checks that a WebAssembly module keeps no data of its own, since it shares Python's memory."""
import sys

data, position = open(sys.argv[1], "rb").read(), 8


def number(position):
    value = shift = 0
    while True:
        byte = data[position]
        value |= (byte & 127) << shift
        shift, position = shift + 7, position + 1
        if byte < 128:
            return value, position


while position < len(data):
    section, (size, start) = data[position], number(position + 1)
    if section == 11:
        sys.exit(f"{sys.argv[1]} has a data section, which would overwrite Python's memory")
    position = start + size
