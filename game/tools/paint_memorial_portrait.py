"""Color and retouch the portrait in its final screen-aligned 8x8 tile cells."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageColor
from memorial_inks import hair_inks, face_inks
from forest_hills_art import tile_color

art = Path(__file__).resolve().parents[1] / 'art'
src = Image.open(art/'memorial-color-study.png').convert('RGB')
ink = hair_inks[0]
coat = ['#0c101c','#333e51','#92acb6','#e5e5d5']
# Keep the skin open in shadow, with a cooler reflected light on the leather.
for y in range(src.height):
    for x in range(src.width):
        r,g,b = src.getpixel((x,y))
        if max(r,g,b)<32:
            color = ImageColor.getrgb(ink)
        elif b>r and y>35:
            color = (int(r*.90),int(g*1.02),int(b*1.13))
        else:
            v=.30*r+.57*g+.13*b
            color=tuple(round(max(0,min(255,((c-v)*.68+v)*1.12+7))) for c in (r,g,b))
        src.putpixel((x,y),color)
d=ImageDraw.Draw(src)
D,S,M,H = face_inks
def line(points,c):d.line(points,fill=c)
def dot(x,y,c):d.point((x,y),fill=c)
# Two different eye widths describe the turn of the head. Keep the warm
# reflected light one shade below the highlights on the bridge of the nose.
# Paint the entire sockets: one row of midtone between brow and lashes
# prevents two dark lines collapsing together on the handheld.
d.polygon([(21,19),(25,18),(29,19),(29,23),(27,25),(22,24)],fill=M)
line([(22,20),(25,19),(27,19),(28,20)],D)
line([(22,23),(24,22),(27,22),(28,23)],D)
line([(23,23),(27,23)],H);dot(26,23,D);dot(27,23,D)
line([(23,24),(25,24)],M);line([(26,24),(28,23)],S)
d.polygon([(33,18),(37,17),(39,18),(38,22),(34,23)],fill=S)
line([(34,18),(36,17),(38,17)],D)
line([(34,21),(36,20),(38,20)],D)
line([(34,21),(37,21)],H);dot(37,21,D)
line([(35,22),(37,22)],M)
line([(32,22),(33,24),(34,26)],M);line([(33,26),(34,26)],H)
line([(31,28),(32,28)],S);dot(35,27,D);dot(36,27,S)
d.polygon([(25,29),(30,29),(33,30),(36,29),(38,29),
           (38,32),(35,34),(30,35),(26,33)],fill=M)
line([(27,31),(29,32),(32,32),(35,31),(37,30)],S)
line([(28,32),(31,32)],D);dot(36,31,D)
line([(30,33),(32,33),(34,32)],M)
line([(30,36),(33,36),(35,35)],M)
# Bright snaps sit inside dark collars, away from the locks of hair.
line([(1,48),(4,47),(6,47)],coat[1]);dot(5,47,coat[2])
line([(44,51),(49,47),(51,47)],coat[1]);dot(50,47,coat[2])
# Pick a legal palette once per screen tile. Reserve the warm ramp for both
# eye tiles and the lips. Hair cells cannot pick the brighter bat inks.
screen=Image.new('RGB',(64,80),ink)
screen.paste(src.crop((0,0,58,36)),(3,24))
screen.paste(src.crop((0,36,58,53)).resize((58,12),Image.Resampling.NEAREST),(3,60))
families=[hair_inks,face_inks,coat]
# Bring the leather shoulders back into the foreground after the torso crop.
jacket=ImageDraw.Draw(screen)
jacket.polygon([(3,71),(5,68),(10,65),(15,64),(13,67),(8,68),(7,71)],fill=coat[1])
jacket.line([(5,68),(9,66),(11,66)],fill=coat[2])
jacket.polygon([(12,71),(15,65),(18,63),(19,65),(17,67),(20,67),(17,71)],fill=coat[1])
jacket.polygon([(39,71),(42,67),(45,64),(49,62),(50,64),(46,67),(48,67),(43,71)],fill=coat[1])
jacket.line([(42,70),(46,67)],fill=coat[2])
jacket.point((47,65),fill=coat[2])
jacket.polygon([(52,65),(55,66),(59,68),(60,71),(57,71),(56,68)],fill=coat[1])
out=tile_color(screen,families).convert('RGB')
for tx,ty in [(3,5),(4,5),(3,6),(4,6),(4,7)]:
    box=(8*tx,8*ty,8*tx+8,8*ty+8)
    out.paste(tile_color(screen.crop(box),[face_inks]).convert('RGB'),box[:2])
# The outer eye shares a tile with the curls. Use the hand-pixeled hair ramp
# here so the lock can turn into the temple shadow against the lighter cheek.
with Image.open(art / 'memorial-temple.png') as temple:
    out.paste(temple.convert('RGB'), (40, 40, 48, 48))
out.crop((3,24,61,72)).save(art/'eddie-memorial-portrait.png')
