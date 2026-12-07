-- Restore separate editing layers from the indexed sprite atlas used by GBDK.
local art = assert(app.params.art_dir, "Pass art_dir pointing at the game's art directory")
local sprite = app.open(art .. "/small-sprites.png")
local base = sprite.layers[1]
local src = base:cel(1).image
local names = {"Pursuing bats", "Incoming bats", "Cassette tapes", "Ground shadows"}
local sections = {{0,15},{16,47},{48,63},{64,79}}
for i, bounds in ipairs(sections) do
  local layer = sprite:newLayer()
  layer.name = names[i]
  local image = Image(160,bounds[2]-bounds[1]+1,ColorMode.INDEXED)
  for y = bounds[1],bounds[2] do
    for x = 0,159 do
      image:drawPixel(x,y-bounds[1],src:getPixel(x,y))
    end
  end
  sprite:newCel(layer,1,image,Point(0,bounds[1]))
end
sprite:deleteLayer(base)
sprite:saveAs(art .. "/small-sprites.aseprite")
