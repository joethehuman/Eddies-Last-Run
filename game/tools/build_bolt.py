"""Pack the lightning trunk and tip into two free 8x16 CGB object pairs."""
from pathlib import Path
from PIL import Image
from forest_hills_art import pack, carray

root = Path(__file__).resolve().parents[1]
# The trunk descends seven pixels to the left. It meets the next cell at x=0.
trunk = [
    '......23','......32','.....23.','....232.',
    '....32..','...23...','..23333.','..22232.',
    '....23..','...232..','...32...','..23....',
    '..32....','.23.....','.32.....','23......',
]
tip = [
    '.......3','......32','.....23.','.....32.',
    '....23..','...23...','..2332..','....32..',
    '...23...','..23....','..32....','.23.....',
    '.2......','2.......','1.......','........',
]
im=Image.new('P',(16,16))
im.putpalette([0,0,0,153,35,63,237,57,74,255,153,130])
pixels=[]
for index,rows in enumerate((trunk,tip)):
    for y,row in enumerate(rows):
        for x,ch in enumerate(row):
            im.putpixel((index*8+x,y),0 if ch=='.' else int(ch))
    for y in (0,8):
        pixels.extend(pack(im.crop((index*8,y,index*8+8,y+8))))
im.save(root/'art/storm-bolt.png',transparency=0)
with (root/'src/storm_bolt.h').open('w') as out:
    carray(out,'static uint8_t','bolt_tiles',pixels)
