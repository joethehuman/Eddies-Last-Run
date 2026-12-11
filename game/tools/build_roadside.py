"""Pack native Aseprite cels by ink index without changing any source pixel."""
from pathlib import Path
from PIL import Image

ART=Path(__file__).resolve().parents[1]/"art"
# Both architecture ramps share the shoulder’s two darkest inks. A wall,
# porch or mailbox can cross a native tile while the soil stays visible.
BUILDING=((16,16,32),(48,40,56),(120,112,136),(200,176,168))
BRICK=((16,16,32),(48,40,56),(152,96,96),(224,176,136))
WELCOME=((16,24,32),(32,72,64),(96,136,128),(232,216,168))
# Offsets align authored ground contacts, preserving the projection anchor.
# Hardware group 2 = 8..11, group 6 = 24..27, plus work index 32..35 for green enamel.
LOTS={
 "tower":("Hawkins water tower",15,8,8),
 "school":("Hawkins middle school",106,29,24),
 "lab":("Hawkins laboratory",194,25,8),
 "welcome":("Welcome to Hawkins",293,21,32),
 "house":("Forest Hills bungalow",12,100,24),
 "trailer":("Cool trailer",111,111,8),
 "ranch":("Forest Hills ranch",203,109,24),
 "warm_trailer":("Warm trailer",298,110,24),
}
SKY={
 "distant_tower":("Distant water tower",0,0),
 "radio_mast":("Distant radio mast",20,0),
 "roof_flat":("Distant flat roof",40,0),
 "roof_pitched":("Distant pitched roof",40,20),
}

def source(name, ink_count=4):
    with Image.open(ART/"roadside"/(name+".png")) as im:
        if im.mode!="P" or im.info.get("transparency")!=0:
            raise ValueError(f"{name}: expected indexed native art with index zero transparent")
        if any(index>ink_count for _,index in im.getcolors()):
            raise ValueError(f"{name}: expected at most {ink_count} material inks")
        return im.copy()

def pack():
    atlas=Image.new("P",(384,144))
    p=[0]*768
    for offset,ramp in ((8,BUILDING),(24,BRICK),(32,WELCOME)):
        p[offset*3:(offset+4)*3]=[v for rgb in ramp for v in rgb]
    atlas.putpalette(p)
    for name,x,y,shift in LOTS.values():
        cel=source(name)
        assert x//96==(x+cel.width-1)//96 and y//72==(y+cel.height-1)//72,name
        inks=cel.point([0]+[shift+i for i in range(4)]+[0]*251)
        atlas.paste(inks,(x,y))
        check=atlas.crop((x,y,x+cel.width,y+cel.height))
        assert check.tobytes()==inks.tobytes(),name
    atlas.save(ART/"roadside.png",transparency=0)
    distant=Image.new("P",(96,40))
    distant.putpalette([255,0,255,16,8,32,40,16,48,96,48,72,168,96,112]+[0]*753)
    for name,x,y in SKY.values():
        cel=source(name)
        distant.paste(cel,(x,y))
        assert distant.crop((x,y,x+cel.width,y+cel.height)).tobytes()==cel.tobytes(),name
    distant.save(ART/"distant-roadside.png",transparency=0)

if __name__=="__main__":
    pack()
