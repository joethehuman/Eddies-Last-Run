"""Draw three individual demobat poses using the memorial's four bat inks."""
from PIL import Image, ImageDraw

WINE = '#76334c'
ROSE = '#ab5960'
LIGHT = '#f1bd94'
NIGHT = '#0c101c'

def paint_bats(panel):
    near = panel.crop((60,32,93,50))
    d = ImageDraw.Draw(panel)
    # Near bat, wings under load. Concave recesses along the trailing edge
    # separate its long fingers. A lifted wrist catches the same light as Eddie.
    d.polygon([(61,42),(63,38),(66,35),(69,32),(73,34),(77,38),
               (78,36),(79,38),(81,37),(81,39),(86,35),(90,34),
               (91,37),(92,41),(89,39),(87,39),(87,43),(85,41),
               (83,41),(82,44),(80,43),(79,46),(81,49),(78,47),
               (77,44),(75,42),(73,42),(72,45),(70,41),(68,40),
               (65,41),(64,43),(64,40)],fill=WINE)
    d.line([(61,42),(64,37),(68,33),(70,33),(74,36),(77,39)],fill=ROSE)
    d.line([(69,34),(69,36),(71,39)],fill=ROSE)
    d.line([(81,40),(85,37),(89,35)],fill=ROSE)
    d.line([(78,40),(79,41),(78,43)],fill=ROSE)
    d.line([(70,34),(72,36),(74,37)],fill=ROSE)
    d.line([(88,36),(86,38),(86,40)],fill=ROSE)
    d.point((69,33),fill=LIGHT);d.point((79,39),fill=LIGHT)
    # Keep the entire right wing out of the gravestone's palette cells.
    cel = panel.crop((60,32,93,50)).resize((28,18), resample=Image.Resampling.NEAREST)
    panel.paste(near,(60,32))
    panel.paste(cel,(60,32))
    # The far bat raises its right wrist; the short left wing is still visible
    # against clear sky. The ragged trailing edges converge into a central tail.
    d.polygon([(136,32),(138,28),(140,27),(144,31),(146,32),
               (146,30),(148,32),(150,30),(152,27),(154,23),(156,24),
               (158,28),(155,27),(154,29),(154,31),(152,30),
               (151,31),(150,34),(148,34),(147,37),(144,39),(145,35),
               (143,34),(141,35),(141,32),(139,31),(138,33),(138,31)],fill=WINE)
    d.line([(136,32),(138,29),(140,28),(144,32)],fill=ROSE)
    d.line([(149,32),(152,28),(154,24),(156,25)],fill=ROSE)
    d.line([(154,25),(153,28)],fill=ROSE)
    d.point((154,24),fill=LIGHT);d.point((147,33),fill=ROSE)
    # Distant bat keeps a single lit wing edge and readable body silhouette.
    d.polygon([(75,25),(79,26),(82,28),(83,27),(84,28),(89,24),
               (88,27),(86,27),(85,29),(83,29),(82,31),(81,29),
               (79,28),(77,29)],fill=WINE)
    d.line([(76,25),(79,26),(81,28)],fill=ROSE)
