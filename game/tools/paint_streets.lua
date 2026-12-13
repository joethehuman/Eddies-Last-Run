-- Establish the editable distance cels from the Hawkins art and type masters.
-- Run only to redraw the timeline. Building the ROM reads the exported PNGs.
-- aseprite -b --script-param art=game/art/roadside --script-param out=... --script game/tools/paint_streets.lua
local a=app.params
local font=Sprite{fromFile=a.art..'/type/Small sign type.png'}.cels[1].image
local ink,wall,trim,light=1,2,3,4
local round=function(z) return math.floor(z+.5) end
local min,max=math.min,math.max
local shop,glass,detail,im,depth,radius,width,right
local function dot(x,y,c)
  if x>=0 and x<80 and y>=0 and y<48 then im:drawPixel(x,y,c) end
end
local function bar(x,y,u,v,c)
  for j=max(0,min(y,v)),min(47,max(y,v)) do
    for i=max(0,min(x,u)),min(79,max(x,u)) do im:drawPixel(i,j,c) end
  end
end
local function line(x,y,u,v,c)
  local steps=max(1,math.abs(u-x),math.abs(v-y))
  for i=0,steps do dot(round(x+i*(u-x)/steps),round(y+i*(v-y)/steps),c) end
end
-- The eye line is fixed at LCD row 53. A distant building stays entirely
-- in the woods until its inner edge clears the paved cells. Move every
-- architectural feature out from the same unrounded vanishing point.
local function X(p)
  if right then return round(radius+width*p*.01) end
  return 79-round(radius+width*(100-p)*.01)
end
local function Y(p)
  return max(0,min(round(radius)<16 and 15 or 39,13+round(depth*p*.01)))
end
local function rect(l,t,r,b,c) bar(X(l),Y(t),X(r),Y(b),c) end
local function beam(l,t,r,b,c) line(X(l),Y(t),X(r),Y(b),c) end
local function roof(l,r,t,b,lcap,rcap,c)
  local x,u,x1,u1=X(l),X(r),X(lcap),X(rcap)
  local y,v=Y(t),Y(b)
  for row=y,v do
    local k=(row-y)/max(1,v-y)
    bar(round(x1+(x-x1)*k),row,round(u1+(u-u1)*k),row,c)
  end
end
-- A window receives a stable center and a non-decreasing glass area.
-- Reveal the mullion only when it leaves glass on both sides.
local function pane(center,size,t,b,c,bars)
  local mid=X(center)
  local w=max(1,round(width*size*.01))
  local l=mid-w//2
  local r=l+w-1
  local top=Y(t)
  local base=top+round(depth*(b-t)*.01)
  bar(l-1,top-1,r+1,base+1,ink)
  bar(l,top,r,base,c)
  if bars and w>=4 then bar(mid,top,mid,base,ink) end
  if bars and w>=8 and base-top>=4 then bar(l,top+1,r,top+1,ink) end
end
local function plate(center,size,cy,source,len,reveal)
  local mid,y=X(center),Y(cy)
  local half=math.floor(width*size/200)
  local limit=source==18 and Y(10)+1 or 0
  if depth>=reveal and 2*half+1>=len+2 then
    bar(mid-half,max(limit,y-3),mid+half,y+3,ink)
    for j=0,4 do
      for i=0,len-1 do
        if font:getPixel(i,source+j)~=0 then dot(mid-len//2+i,y-2+j,light) end
      end
    end
  elseif half>=1 then
    local h=(depth>=24 and 2 or 1)
    bar(mid-half,max(limit,y-h),mid+half,y+h,ink)
    bar(mid-half+1,y,mid+half-1,y,trim)
    if half>=3 then
      for i=mid-half+1,mid+half-1,3 do dot(i,y,light) end
    end
  end
end

local function far(subject)
  local x,y=X(0),Y(0)
  local r=X(100)
  local b=Y(subject=='trailer' and 24 or 29)
  bar(x,y,r,b,wall)
  if depth>=8 then bar(x,b,r,b,ink) end
  local top=Y(-8)
  if subject=='school' then
    bar(x,top,r,y,wall)
    line(x,top,r,top,trim)
    roof(31,69,-25,0,47,53,wall)
    beam(32,-10,48,-25,trim)
    beam(52,-25,68,-10,trim)
    bar(X(39),y,X(61),b,ink)
    if depth>=10 then beam(38,27,62,27,trim) end
  elseif subject=='lab' then
    rect(0,-8,100,4,wall)
    beam(0,-8,100,-8,trim)
    rect(35,-16,65,27,wall)
    beam(35,-16,65,-16,trim)
    beam(50,0,50,25,ink)
  elseif subject=='trailer' then
    roof(0,100,-10,0,18,75,wall)
    beam(13,-8,76,-8,trim)
    if depth>=6 then beam(4,-1,96,-1,trim) end
    beam(26,4,26,18,ink)
  else
    if subject=='house' then
      roof(0,100,-29,0,41,53,wall)
      beam(3,-1,43,-29,trim)
      beam(43,-29,87,-1,trim)
    else
      roof(0,100,-14,0,19,72,wall)
      beam(20,-14,72,-14,trim)
    end
    beam(0,0,100,0,trim)
    beam(26,4,26,22,ink)
  end
  im=glass
  if depth>=5 then
    local c=depth>=10 and light or trim
    if subject=='lab' or subject=='school' then
      beam(11,10,23,10,c) beam(77,10,89,10,c)
      if depth>=9 then dot(X(50),Y(10),trim) end
    else
      beam(48,10,69,10,c)
      if depth>=8 and subject=='trailer' then dot(X(26),Y(10),trim) end
    end
  end
end

local function tower()
  im=shop
  local foot=Y(45)
  -- The tank is one closed volume, including the poses before type fits.
  -- Hold both end caps around the sign even when the text is full width.
  if depth<12 then
    for _,s in ipairs({{25,13},{75,87}}) do beam(s[1],4,s[2],45,trim) end
    if depth>=9 then beam(14,38,86,38,trim) end
    if depth>=10 then dot(X(13),foot,ink) dot(X(87),foot,ink) end
    roof(0,100,-35,-15,45,55,wall)
    rect(3,-16,97,10,wall)
    beam(0,-16,100,-16,trim)
    if depth>=7 then beam(12,9,88,9,trim) end
    return
  end
  local t=max(4,Y(-18))
  local b=Y(10)
  local left,right=X(4),X(96)
  for _,side in ipairs({{26,12},{74,88}}) do
    local p,q=X(side[1]),X(side[2])
    for i=-1,1 do line(p+i,b,q+i,foot,ink) end
    line(p,b,q,foot-1,trim)
    if depth>=29 then line(p+1,b,q+1,foot-1,wall) end
    bar(q-1,foot,q+1,foot,ink)
    if depth>=23 then bar(q-1,foot-1,q+1,foot-1,trim) end
  end
  local tie=foot-max(1,round(depth*.08))
  if tie>b+1 then
    line(X(26),b+1,X(84),tie,trim)
    line(X(74),b+1,X(16),tie,trim)
    line(X(16),tie,X(84),tie,trim)
  end
  bar(left-1,t,right+1,b,ink)
  bar(X(12),b+1,X(88),b+1,ink)
  bar(left,t+1,right,b-1,wall)
  bar(X(12),b,X(88),b,wall)
  local top=max(0,t-round(depth*.18))
  local cx=X(50)
  for y=top,t-1 do
    local w=round(width*.47*(y-top+1)/(t-top))
    bar(cx-w,y,cx+w,y,wall)
    if y==top then bar(cx-1,y,cx+1,y,trim) end
  end
  im=glass
  line(X(2),t-1,cx,top,trim)
  line(cx,top,X(98),t-1,wall)
  if depth>=22 then line(X(19),t-2,cx-1,top,light) end
  bar(left,t,right,t,ink)
  bar(left,t+1,right,t+1,trim)
  if depth>=22 then bar(X(14),t+1,X(56),t+1,light) end
  bar(left,t+1,left,b,trim)
  bar(right,t+1,right,b,trim)
  bar(left,b,right,b,trim)
  if depth>=26 then bar(X(12),b,X(37),b,light) end
  im=detail
  -- Keep the whole inscription on a single baseline as the tank rounds out.
  local cy=12
  if depth>=30 and right-left>=27 then
    local x=min(max(cx-12,left+2),right-26)
    bar(left+1,max(t+2,cy-3),right-1,min(b-1,cy+3),ink)
    for j=0,4 do
      for i=0,24 do
        if font:getPixel(i,j)~=0 then dot(x+i,cy-2+j,light) end
      end
    end
  elseif depth>=15 then
    bar(left+1,max(t+2,cy-1),right-1,min(b-1,cy+1),ink)
    bar(left+2,cy,right-2,cy,trim)
    if depth>=22 then
      for i=left+2,right-2,3 do dot(i,cy,light) end
    end
  end
end

local function school()
  im=shop
  if depth<14 then return far("school") end
  rect(0,-7,100,29,ink)
  rect(4,-4,96,25,wall)
  rect(5,-1,94,21,trim)
  beam(2,-7,98,-7,trim)
  if depth>=23 then beam(3,-7,52,-7,light) end
  rect(30,-13,70,30,ink)
  roof(30,70,-25,-13,46,54,ink)
  beam(32,-13,48,-25,trim)
  beam(52,-25,68,-13,trim)
  beam(48,-25,52,-25,trim)
  beam(31,-13,69,-13,trim)
  if depth>=18 then
    rect(36,-11,64,25,trim)
    rect(40,2,60,25,ink)
    beam(34,-15,48,-25,light)
  end
  im=glass
  for _,p in ipairs({11,23,77,89}) do
    pane(p,6,4,15,light,false)
    if depth>=36 then
      local mid,w=X(p),max(1,round(width*.06))
      bar(mid-w//2,Y(4)+1,mid-w//2+w-1,Y(4)+1,wall)
    end
  end
  local mid=X(50)
  local half=max(1,round(width*.053))
  bar(mid-half,Y(7),mid+half,Y(7)+round(depth*.09),light)
  bar(mid,Y(7),mid,Y(22),ink)
  beam(35,26,65,26,light)
  im=detail
  plate(50,34,-6,12,11,31)
end

local function lab()
  im=shop
  if depth<12 then return far("lab") end
  rect(0,-8,100,28,ink)
  rect(4,-5,96,25,wall)
  beam(0,-8,100,-8,trim)
  rect(36,-15,64,28,ink)
  beam(36,-15,64,-15,trim)
  rect(38,-12,62,25,trim)
  rect(41,-9,59,-4,wall)
  rect(42,0,58,24,ink)
  rect(15,-18,23,-9,wall)
  beam(15,-18,23,-18,trim)
  beam(56,-26,56,-15,trim)
  if depth>=22 then
    beam(53,-22,59,-22,light)
    rect(17,-16,21,-11,trim)
  end
  im=glass
  for _,p in ipairs({18,82}) do
    local mid=X(p)
    local half=max(1,round(width*.114))
    local base=Y(10)
    local h=max(1,round(depth*.049))
    local top=base-h+1
    if depth>=19 then
      bar(mid-half,top-h-1,mid+half,top-2,trim)
      bar(mid-half,top-1,mid+half,top-1,ink)
    end
    bar(mid-half,top,mid+half,base,light)
    local split=max(1,round(width*.04))
    if half>=3 then
      bar(mid-split,top-h-1,mid-split,base,ink)
      bar(mid+split,top-h-1,mid+split,base,ink)
    else
      bar(mid,top,mid,base,ink)
    end
  end
  if depth>=14 then
    local mid=X(50)
    local half=max(1,round(width*.05))
    bar(mid-half,Y(5),mid+half,Y(5)+round(depth*.09),light)
    bar(mid,Y(5),mid,Y(22),ink)
    if depth>=24 then beam(39,25,61,25,light) end
  end
  im=detail
  if depth>=16 then plate(18,33,21,18,11,31) end
end

local function home(bungalow)
  im=shop
  if depth<11 then return far(bungalow and "house" or "ranch") end
  rect(3,0,97,28,ink)
  rect(7,2,94,25,wall)
  rect(9,3,78,21,trim)
  if depth>=10 then
    rect(72,-19,79,-5,wall)
    beam(71,-19,80,-19,trim)
    if depth>=21 then
      rect(74,-17,78,-5,trim)
      beam(71,-19,80,-19,light)
    end
  end
  if bungalow then
    roof(0,100,-29,0,41,53,ink)
    beam(3,-1,43,-29,trim)
    beam(43,-29,46,-29,trim)
    beam(46,-29,87,-1,trim)
    if depth>=12 then
      roof(11,76,-24,-4,40,47,wall)
      beam(6,-3,43,-29,light)
    end
  else
    roof(0,100,-14,0,19,72,ink)
    if depth>=10 then roof(9,78,-12,-3,21,63,wall) end
    beam(63,-14,88,-1,trim)
    beam(19,-14,63,-14,trim)
    beam(4,-1,19,-14,wall)
  end
  im=glass
  beam(3,0,94,0,depth<13 and trim or light)
  rect(15,4,35,24,ink)
  if depth>=14 then
    rect(20,7,30,16,wall)
    beam(12,25,39,25,light)
    if depth>=20 then
      rect(22,7,28,13,trim)
      beam(11,3,11,21,light)
      beam(76,3,76,21,light)
      rect(84,6,89,16,ink)
    end
  end
  pane(57,23,6,16,light,true)
  im=detail
  if bungalow and depth>=19 then
    pane(43,10,-15,-8,trim,false)
    if depth>=39 then beam(43,-15,43,-8,ink) end
  end
end

local function trailer(warm)
  im=shop
  if depth<11 then return far("trailer") end
  rect(0,0,100,22,ink)
  roof(0,100,-10,0,18,75,ink)
  rect(4,1,96,19,wall)
  roof(5,95,-8,0,19,74,wall)
  if depth>=14 then
    rect(68,-15,78,-9,wall)
    beam(68,-15,78,-15,trim)
  end
  rect(18,0,36,22,ink)
  if depth>=13 then rect(21,3,33,19,wall) end
  for _,p in ipairs({52,75}) do rect(p,22,p+7,26,ink) end
  im=glass
  beam(13,-8,76,-8,depth>=16 and light or trim)
  beam(4,-1,96,-1,trim)
  beam(8,18,94,18,trim)
  if not warm then
    rect(40,9,95,12,trim)
    rect(4,9,13,12,trim)
  end
  pane(27,6,5,11,light,false)
  pane(61,26,4,13,light,true)
  beam(17,22,37,22,light)
  if depth>=19 then
    beam(80,0,80,18,trim)
    rect(86,4,90,13,ink)
    if depth>=34 then beam(88,6,88,11,trim) end
  end
  im=detail
  if depth>=25 then
    if Y(-15)<Y(-14) then beam(70,-14,76,-14,wall) end
    beam(73,-8,94,-3,trim)
    beam(6,-3,15,-8,trim)
  end
end

local function mailbox()
  local x=round(radius*1.42)
  if x<25 or x>=92 then return end
  local y=13+round((x-5)*.26)
  local foot=13+round((x-6)*.417)
  local w=min(round(x*.095),1+(x-25)//4)
  local h=min(round(x*.070),w+1)
  im=shop
  if x<45 then bar(x,y,x,foot,ink)
  else
    bar(x-1,y,x+1,foot,ink)
    bar(x,y,x,foot-1,trim)
  end
  bar(x-w,y+1,x+w,y+h,ink)
  bar(x-w+1,y,x+w-1,y+h,ink)
  im=glass
  bar(x-w+1,y+1,x+w-1,y+h-1,h>2 and wall or trim)
  if w>2 then
    bar(x-w+2,y+1,x+w-1,y+1,trim)
    bar(x-w+2,y+1,x-w+2,y+h-1,ink)
    im=detail
    local rise=max(1,y-13-round(.205*(x-5)))
    bar(x,y-rise,x,y+1,trim)
    bar(x,y-rise,x+rise,y-rise+(x>=45 and 1 or 0),light)
  end
end

local function sequence(name,source,side,scale,paint,variant)
  local palette=Sprite{fromFile=a.art..'/'..source..'.png'}.palettes[1]
  local spr=Sprite(80,48,ColorMode.INDEXED)
  spr:setPalette(palette)
  local building=spr.layers[1]
  building.name='Structure'
  local windows=spr:newLayer()
  windows.name='Windows and trim'
  local type=spr:newLayer()
  type.name='Signs and details'
  right=side>0
  for i=1,144 do
    if i>1 then spr:newEmptyFrame() end
    spr.frames[i].duration=.033
    shop,glass,detail=Image(spr.spec),Image(spr.spec),Image(spr.spec)
    local t=(i-1)/140
    radius=11+70*t*(.70+.30*t)
    depth=3+77*t*(.675+.325*t)
    width=depth*scale
    paint(variant)
    for _,pair in ipairs({{building,shop},{windows,glass},{type,detail}}) do
      if not pair[2]:isEmpty() then spr:newCel(pair[1],i,pair[2]) end
    end
  end
  for _,t in ipairs({{1,29,'Horizon'},{30,63,'Approach'},{64,93,'Pass'},{94,144,'Exit'}}) do
    local tag=spr:newTag(t[1],t[2]);tag.name=t[3]
  end
  spr:saveAs(a.out..'/'..name..'.aseprite')
end
sequence('tower','Hawkins water tower',1,1.03,tower)
sequence('school','Hawkins middle school',-1,1.30,school)
sequence('lab','Hawkins laboratory',1,1.31,lab)
sequence('house','Forest Hills bungalow',-1,1.07,home,true)
sequence('ranch','Forest Hills ranch',1,1.18,home,false)
sequence('trailer','Cool trailer',-1,1.20,trailer,false)
sequence('warm_trailer','Warm trailer',-1,1.24,trailer,true)
sequence('mailbox','Warm trailer',1,1,mailbox)
