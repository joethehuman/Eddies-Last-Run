"""Project the Upside Down roadside architecture into the running camera."""

from math import cos, sin, tau
from PIL import ImageDraw

# All inks are indices in the shared CGB road palettes.
WINE = 2
SHADE, SIDING, STONE, GLASS = 4, 5, 6, 7
DIRT, DITCH = 20, 21
METAL, RUST, TRIM, SIGN = 24, 25, 26, 27
BLACK, MAROON = 9, 10
GLYPHS = {
    "A": ("010","101","111","101","101"),
    "B": ("110","101","110","101","110"),
    "H": ("101","101","111","101","101"),
    "I": ("111","010","010","010","111"),
    "K": ("101","110","100","110","101"),
    "L": ("100","100","100","100","111"),
    "M": ("101","111","111","101","101"),
    "N": ("101","111","111","111","101"),
    "S": ("111","100","111","001","111"),
    "W": ("101","101","111","111","101"),
}


class Site:
    def __init__(self, image, depth, side):
        self.draw = ImageDraw.Draw(image)
        self.depth = depth
        self.side = side

    def point(self, x, z, h):
        scale = 78/max(.15,z+self.depth)
        return round(80+self.side*x*scale), round(53+(1.09-h)*scale)

    def polygon(self, points, ink):
        if all(z+self.depth>.20 for _,z,_ in points):
            self.draw.polygon([self.point(*p) for p in points],fill=ink)

    def line(self, points, ink, thickness=.02):
        depth=min(z+self.depth for _,z,_ in points)
        if depth>.20:
            width=max(1,min(8,round(78*thickness/depth)))
            self.draw.line([self.point(*p) for p in points],fill=ink,width=width)

    def front(self, x0,x1,z,h0,h1,ink):
        self.polygon([(x0,z,h0),(x1,z,h0),(x1,z,h1),(x0,z,h1)],ink)

    def sidewall(self, x,z0,z1,h0,h1,ink):
        self.polygon([(x,z0,h0),(x,z1,h0),(x,z1,h1),(x,z0,h1)],ink)

    def ground(self, x0,x1,z0,z1,h,ink):
        self.polygon([(x0,z0,h),(x1,z0,h),(x1,z1,h),(x0,z1,h)],ink)

    def box(self,x0,x1,z0,z1,h0,h1,ink,side,top):
        self.sidewall(x0,z0,z1,h0,h1,side)
        self.front(x0,x1,z0,h0,h1,ink)
        self.ground(x0,x1,z0,z1,h1,top)

    def lettering(self,text,x0,x1,z,h0,h1):
        a,b=self.point(x0,z,h1),self.point(x1,z,h0)
        left,right=sorted((a[0],b[0]))
        top,bottom=a[1],b[1]
        if right<0 or left>159:
            return
        self.draw.rectangle((left,top,right,bottom),fill=METAL,outline=RUST)
        width=len(text)*4-1
        if right-left<width+2 or bottom-top<6:
            return
        start=(left+right-width+1)//2
        y0=(top+bottom-4)//2
        for i,char in enumerate(text):
            for j,row in enumerate(GLYPHS[char]):
                for k,mark in enumerate(row):
                    if mark=="1":
                        self.draw.point((start+4*i+k,y0+j),fill=SIGN)

    def stems(self,x,z,h,hand):
        # An uneven creeping network runs from the soil over siding and gaps.
        main=[(x+.37*hand,z+.12,0),(x+.10*hand,z+.07,.24*h),
              (x-.12*hand,z,.39*h),(x+.06*hand,z-.02,.61*h),
              (x-.22*hand,z-.04,.78*h),(x-.13*hand,z,.96*h)]
        self.line(main,BLACK,.12)
        self.line([(a+.026,b,c+.022) for a,b,c in main],MAROON,.043)
        for i,direction in ((1,-1),(2,1),(3,-1),(4,1)):
            a,b,c=main[i]
            u=hand*direction
            self.line([(a,b,c),(a+.19*u,b-.018,c+.15*h),
                       (a+.38*u,b+.06,c+.12*h),(a+.57*u,b+.17,c+.22*h)],BLACK,.047)
            self.line([(a,b-.009,c),(a+.19*u,b-.025,c+.15*h)],MAROON,.022)

    def trailer(self,x0,z0,style):
        x1,z1=x0+1.46,z0+2.35
        self.ground(x0-.30,x1+.38,z0-.35,z1+.60,.01,DIRT)
        self.box(x0+.13,x1-.09,z0+.08,z1,.02,.25,SHADE,DITCH,SIDING)
        self.box(x0,x1,z0,z1,.25,1.26,STONE,SIDING,GLASS)
        self.polygon([(x0-.04,z0-.04,1.24),(x1+.06,z0-.04,1.24),
                      ((x0+x1)/2,z0-.04,1.50)],SIDING)
        self.polygon([(x0-.05,z0-.04,1.24),((x0+x1)/2,z0-.04,1.50),
                      ((x0+x1)/2,z1+.08,1.50),(x0-.05,z1+.08,1.24)],SHADE)
        self.line([(x0-.05,z0-.05,1.23),(x1+.06,z0-.05,1.23)],GLASS)
        for y in (.43,.56,.69,.82,.95):
            self.line([(x0,z0-.02,y),(x1,z0-.02,y)],SIDING)
        self.front(x0+.13,x0+.78,z0-.025,.67,1.14,SHADE)
        self.front(x0+.20,x0+.45,z0-.031,.73,1.07,RUST if style else WINE)
        self.front(x0+.97,x1-.12,z0-.03,.29,1.08,SHADE)
        self.line([(x0+1.03,z0-.038,.38),(x0+1.03,z0-.038,1.06)],GLASS)
        self.ground(x0+.90,x1,z0-.38,z0,.18,SIDING)
        self.sidewall(x0-.01,z0+.75,z0+1.64,.68,1.01,SHADE)
        self.sidewall(x0-.02,z0+.81,z0+1.56,.77,.94,WINE)
        self.stems(x0+.33,z0-.05,1.37,(-1 if style else 1))

    def water_tower(self):
        cx,cz=2.16,1.5
        base,low,top=0,1.66,2.60
        self.ground(1.25,3.38,.15,2.75,.01,DITCH)
        for z in (-.46,.57):
            for x in (-.50,.48):
                self.line([(cx+1.35*x,cz+z,base),(cx+x,cz+z*.76,1.95)],SHADE,.079)
                self.line([(cx+1.35*x+.02,cz+z-.03,base),(cx+x+.02,cz+z*.76-.03,1.95)],STONE,.03)
            # The front catwalk and tapered piers leave daylight under the tank.
            # A single hanging intake pipe breaks the symmetry of the silhouette.
        self.line([(cx-.62,cz-.46,1.30),(cx+.57,cz-.46,1.30)],STONE,.055)
        self.line([(cx+.07,cz-.22,1.58),(cx+.07,cz-.22,.34),
                   (cx+.15,cz-.22,.24),(cx+.34,cz-.22,.24)],SIDING,.085)
        for i in range(13):
            a,b=tau*i/26+tau/2,tau*(i+1)/26+tau/2
            x0,z0=cx+.93*cos(a),cz+.73*sin(a)
            x1,z1=cx+.93*cos(b),cz+.73*sin(b)
            ink=(SHADE,SIDING,STONE,STONE,STONE,STONE,STONE,STONE,GLASS,STONE,STONE,SIDING,SHADE)[i]
            self.polygon([(x0,z0,low),(x1,z1,low),(x1,z1,top),(x0,z0,top)],ink)
            self.polygon([(x0,z0,low),(cx,cz,1.48),(x1,z1,low)],SIDING)
            self.polygon([(x0,z0,top),(cx,cz,2.88),(x1,z1,top)],SIDING)
            self.line([(x0,z0,top),(x1,z1,top)],GLASS,.045)
        self.lettering("HAWKINS",1.17,3.19,cz-.746,1.97,2.47)
        self.line([(cx,cz,2.86),(cx-.10,cz,3.10)],MAROON,.036)
        self.stems(cx-.52,cz-.57,1.86,1)
        self.stems(cx+.66,cz-.45,1.42,-1)

    def middle_school(self):
        self.ground(1.16,4.09,.10,3.31,.01,DITCH)
        self.ground(1.05,2.39,-.18,.63,.018,SIDING)
        self.box(1.42,4.09,.55,3.42,.05,1.71,STONE,SIDING,GLASS)
        for h in (.29,.47,.63,.81,1.31,1.53):
            self.line([(2.55,.52,h),(4.05,.52,h)],SIDING,.02)
        self.box(1.56,2.62,.24,1.80,.03,1.97,SIDING,SHADE,STONE)
        self.front(1.60,2.55,.23,.12,1.19,SHADE)
        self.front(1.77,2.42,.22,.27,.98,STONE)
        self.front(1.88,2.29,.20,.31,.93,SHADE)
        self.front(1.95,2.04,.19,.55,.91,WINE)
        self.front(2.14,2.23,.19,.55,.91,WINE)
        self.lettering("HMS",1.56,2.57,.21,1.29,1.78)
        for x in (2.77,3.29,3.82):
            self.front(x,x+.35,.51,.95,1.37,SHADE)
            self.line([(x,.50,1.39),(x+.35,.50,1.39)],GLASS)
        self.stems(2.66,.49,1.77,-1)
        self.stems(3.84,.47,1.41,1)

    def laboratory(self):
        self.ground(1.09,4.8,-.1,3.50,.015,DIRT)
        self.box(1.64,4.8,.41,3.64,.02,1.94,STONE,SIDING,GLASS)
        self.front(1.58,4.76,.38,1.46,1.87,SHADE)
        self.front(1.77,4.70,.37,1.55,1.70,STONE)
        for x in (1.77,2.23,2.72,3.19,3.67,4.13):
            self.front(x,x+.32,.36,1.53,1.74,WINE)
        self.front(1.86,2.7,.39,.05,1.28,SHADE)
        self.front(2.05,2.55,.35,.05,1.06,SIDING)
        self.line([(2.30,.34,.05),(2.30,.34,1.05)],STONE)
        self.box(1.22,2.18,-.05,.15,.16,.78,SIDING,SHADE,GLASS)
        self.lettering("LAB",1.24,2.17,-.08,.28,.71)
        for dx,dz in ((1.9,1.6),(3.2,2.25)):
            self.line([(dx,dz,1.92),(dx+.05,dz,2.58)],SHADE,.039)
            self.line([(dx-.22,dz,2.49),(dx+.37,dz,2.45)],GLASS)
        self.stems(2.80,.34,1.99,-1)
        self.stems(3.95,.35,1.91,1)


def draw_landmark(image, kind, progress):
    depth=13.10-progress/15
    side=(1,-1,1,-1)[kind]
    across=Site(image,depth+1.9,-side)
    across.trailer(1.57,.78,kind&1)
    near=Site(image,depth,side)
    if kind==0:
        near.water_tower()
    elif kind==1:
        near.middle_school()
    elif kind==2:
        near.laboratory()
    else:
        near.trailer(1.51,.08,1)
        near.trailer(2.42,2.95,0)
