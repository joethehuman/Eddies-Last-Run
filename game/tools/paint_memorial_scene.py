"""Update the editable results screen with the Hellfire memorial vignette."""
from pathlib import Path
from PIL import Image,ImageDraw
from memorial_bats import paint_bats
from build_art import FONT
from cover import draw_glyph
art=Path(__file__).resolve().parents[1]/'art'
path=art/'panels/results.png'
im=Image.open(path).convert('RGB')
d=ImageDraw.Draw(im)
ink='#0c101c'; stone='#92acb6'; rim='#e5e5d5'; slate='#333e51'; red='#ef5365'; cream='#f4daae'
d.rectangle((0,20,159,73),fill=ink)
paint_bats(im)
im.paste(Image.open(art/'eddie-memorial-portrait.png'),(3,24))
# One clean arched slab, beveled on the lit side, seated on a continuous plinth.
d.polygon([(94,52),(94,37),(96,33),(99,29),(104,26),(108,25),(115,25),(119,26),(124,29),(127,33),(129,37),(129,52)],fill=slate)
d.polygon([(96,52),(96,37),(98,33),(101,30),(105,28),(108,27),(115,27),(119,28),(123,31),(126,35),(127,38),(127,52)],fill=stone)
d.line([(97,48),(97,38),(99,34),(102,31),(106,29),(110,28),(115,28)],fill=rim)
# The heart is contained in two columns of tiles, clear of the bevel.
d.polygon([(105,36),(107,34),(109,34),(112,37),(115,34),(117,34),(119,36),(119,40),(112,47),(105,40)],fill=slate)
d.polygon([(106,37),(108,35),(109,35),(112,38),(115,35),(117,35),(118,37),(118,39),(112,45),(106,39)],fill=red)
d.rectangle((92,53,131,56),fill=slate)
d.line((93,53,130,53),fill=stone)
caption='HELLFIRE LIVES!'
left=112-(len(caption)*6-1)//2
for ch in caption:
    draw_glyph(d,left,64,FONT[ch].split(),cream)
    left+=6
# Keep the divider in the last row of the body tile, and the controls entirely
# in footer tiles. Redraw both controls so rerunning the recipe is idempotent.
d.rectangle((0,120,159,126),fill=ink)
d.line((0,127,159,127),fill='#76334c')
d.rectangle((0,128,159,143),fill='#25243a')
for x,key,label in [(8,'A','RETRY'),(100,'B','TITLE')]:
    d.polygon([(x+2,129),(x+12,129),(x+14,131),(x+14,140),(x+12,142),
               (x+2,142),(x,140),(x,131)],outline=cream)
    draw_glyph(d,x+5,133,FONT[key].split(),cream)
    for i,ch in enumerate(label):
        draw_glyph(d,x+20+i*6,133,FONT[ch].split(),cream)
im.save(path)
