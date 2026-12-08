"""Pack the native menu illustrations into banked backgrounds."""
from pathlib import Path
from PIL import Image, ImageChops
from forest_hills_art import tile_color, pack, carray, palette555
from build_art import FONT
from cover import score_digits
root=Path(__file__).resolve().parents[1]
palettes=[
 ['#0c101c','#333e51','#92acb6','#e5e5d5'],
 ['#0c101c','#76334c','#92acb6','#f4daae'],
 ['#25243a','#76334c','#92acb6','#f4daae'],
 ['#0c101c','#76334c','#ab5960','#f1bd94'],
 ['#0c101c','#342531','#eba960','#f4daae'],
]
title_palette = ['#0c101c','#76334c','#ef5365','#f4daae']
menu_palettes = palettes + [title_palette]
# Results uses the unused cassette palette and two additional hardware slots.
result_palettes = menu_palettes.copy()
result_palettes[4] = ['#333e51','#92acb6','#ef5365','#f4daae']
from memorial_inks import hair_inks, face_inks
result_palettes += [hair_inks, face_inks]
for group,names in [('menu',['guide','pause']),('result',['results'])]:
 with (root/'src'/(group+'_panel_data.h')).open('w') as out:

  for index,name in enumerate(names):
   source = Image.open(root/'art/panels'/(name+'.png')).convert('RGB')
   im = tile_color(source, menu_palettes)
   if group == 'menu':
    changed = ImageChops.difference(source, im.convert('RGB')).getbbox()
    if changed:
     raise ValueError(f'{name} artwork exceeds its tile palettes in {changed}')
   if group == 'result':
    # Only the illustration uses the portrait inks. Keep footer and score tiles exact.
    bounds = (0,16,160,72)
    art = tile_color(source.crop(bounds), result_palettes)
    # A legal native painting must survive packing with every color intact.
    if ImageChops.difference(source.crop(bounds),art.convert("RGB")).getbbox():
     raise ValueError("Memorial artwork exceeds its tile palettes")
    im.putpalette(art.getpalette())
    im.paste(art, bounds[:2])
   tiles={};ids=[];attrs=[]
   for y in range(0,144,8):
    for x in range(0,160,8):
     t=im.crop((x,y,x+8,y+8));attrs.append(t.getpixel((0,0))//4)
     ids.append(tiles.setdefault(pack(t.point(lambda n:n%4)),len(tiles)))
   limit = 255  # Backgrounds use bank 0 and score glyphs use bank 1.
   assert len(tiles)<=limit,(name,len(tiles))
   carray(out,'static uint8_t',f'data{index}',[b for t in tiles for b in t])
   carray(out,'static uint8_t',f'map{index}',ids);carray(out,'static uint8_t',f'attrs{index}',attrs)
  if group=='result':
   carray(out,'static uint16_t','memorial_colors',palette555(result_palettes[4:]))
  out.write('static const struct Panel panels[] = {\n')
  for index in range(len(names)):out.write(f'    {{sizeof(data{index})/16,data{index},map{index},attrs{index}}},\n')
  out.write('};\n')

with (root/'src/panel_colors.h').open('w') as out:
 carray(out,'uint16_t','panel_palette',palette555(palettes+[title_palette]))
