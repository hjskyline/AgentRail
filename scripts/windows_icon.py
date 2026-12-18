"""Package the PNG sizes from macos/icon.swift in a Windows ICO container."""
from pathlib import Path
from struct import pack

images = []
for n, suffix in [(16, ''), (32, ''), (32, '@2x'), (128, ''), (256, '')]:
    p = Path(f'build/AppIcon.iconset/icon_{n}x{n}{suffix}.png')
    images.append((2*n if suffix else n, p.read_bytes()))
offset = 6 + 16*len(images)
with open('windows/AppIcon.ico', 'wb') as f:
    f.write(pack('<HHH', 0, 1, len(images)))
    for n, b in images:
        f.write(pack('<BBBBHHII', n%256, n%256, 0, 0, 1, 32, len(b), offset))
        offset += len(b)
    for _, b in images:
        f.write(b)
