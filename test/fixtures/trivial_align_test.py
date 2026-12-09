#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow"]
# ///
# Trivial kitty graphics alignment probe.
# Generates a 1-cell periwinkle PNG, sized to the terminal's measured cell size (CSI 16t), transmits it as image id 99
# via kitty virtual placement, then prints three rows:
#   row 1: [image cell] [plain periwinkle cell] [plain periwinkle cell]
#   row 2: [plain cell] [plain cell] [plain cell]  (reference)
#   row 3: [image cell alone at col 0]
# Screenshot the output and compare left edges to detect sub-cell inset.
import base64
import os
import re
import select
import sys
import termios
import tty
from PIL import Image


def measure_cell():
    """Ask the terminal for its cell size in device px (CSI 16t -> CSI 6;H;W t)."""
    fd = os.open("/dev/tty", os.O_RDWR)
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        os.write(fd, b"\x1b[16t")
        buf = b""
        while select.select([fd], [], [], 2.0)[0]:
            buf += os.read(fd, 64)
            m = re.search(rb"\x1b\[6;(\d+);(\d+)t", buf)
            if m:
                return int(m.group(2)), int(m.group(1))
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        os.close(fd)
    sys.exit("error: no reply to CSI 16t; cannot size the image to a cell")


cellw, cellh = measure_cell()
img = Image.new("RGBA", (cellw, cellh), (153, 153, 255, 255))
png_path = "/tmp/trivial_align_1cell.png"
img.save(png_path)

b64 = base64.b64encode(png_path.encode()).decode()
transmit = f"\x1b_Ga=T,U=1,i=99,f=100,t=f,c=1,r=1,q=2;{b64}\x1b\\"

PH = "\U0010EEEE"
RD = ["̅", "̍", "̎", "̐", "̒"]
peri_bg = "\x1b[48;2;153;153;255m"
reset = "\x1b[0m"
img_cell = f"\x1b[38;5;99m{peri_bg}{PH}{RD[0]}{RD[0]}{reset}"

row1 = f"{transmit}{img_cell}{peri_bg} {reset}{peri_bg} {reset}"
row2 = f"{peri_bg} {reset}{peri_bg} {reset}{peri_bg} {reset}"
row3 = f"{img_cell}"

print(row1)
print(row2)
print(row3)
