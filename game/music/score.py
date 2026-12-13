"""Buying Time. Four groups of four sixteenths in each bar."""
from voices import band

def riff(notes, drums, lead=None, twin=None):
    guitar = notes.replace('|', ' ').split()
    kit = ''.join(drums.split())
    assert len(guitar) == len(kit) == 16, (notes, drums)
    def line(melody):
        if not melody:
            return [None]*16
        row = melody.replace('|', ' ').split()
        assert len(row) == 16, melody
        return row
    return b''.join(band(*args) for args in zip(guitar, kit, line(lead), line(twin)))


# The Ab is the high point of the first answer.
PICK = [
 riff('D - d F | - d Ab G | - d d Eb | - . d d', 'C.xK S.kK x.kk S.xk'),
 riff('D - d F | - d Ab G | - d d C  | - Eb d d', 'K.xK S.kK x.kk S.Kk'),
 riff('D - d F | - d Ab G | - d d Eb | - . d d', 'K.xK S.kK x.kk S.xk'),
 riff('Bb - a a | /C3 - a a | Bb - A - | Ab G F Eb', 'K.kh S.kk K.xK S123'),
]
DRIVE = [
 riff('>d d d F | - d Ab G | d d d Eb | - d d d', 'C.kK S.kK K.kk S.Xk'),
 riff('>d d d F | - d Ab G | d d d C  | d Eb d d', 'K.kK S.kK K.kk S.Kk'),
 riff('>d d d F | - d Ab G | d d d Eb | - d d d', 'K.kK S.kK K.kk S.Xk'),
 riff('Bb - d d | /C3 - d d | Bb - A - | Ab G F Eb', 'K.kh S.kk K.xK S123'),
 riff('D - d d | d F - d | d d Ab G | - d Eb d', 'C.kk Sx.K k.Kk S.xk'),
 riff('D - d d | d F - d | d d C Eb | . d d d', 'K.kk Sx.K k.Kk S.Kk'),
 riff('Bb - - bb | bb - C3 - | - c3 c3 A | - - a a', 'K.xk S.Kx k.kk S.xk'),
 riff('D - d d | Eb - G - | /Ab - - - | . . d d', 'K.kk SKxK C.s. ..kk')
]

# D F Ab G | Eb D. The last Eb in bar 2 hangs across the pedal.
CALL = [
 riff('D - d F | - d Ab G | - d d Eb | - . d d', 'C.xK S.kK x.kk S.xk', '>D - - F | - - ^Ab =G | ~G - - Eb | ~Eb . - -'),
 riff('D d d F | - d Ab G | d d d C | - Eb d d', 'K.xK S.kK K.kk S.Kk', 'D - - F | - - =G A | ~A - =G F | - =Eb - .'),
 riff('>d d d F | - d Ab G | d d d Eb | - d d d', 'K.kK S.kK K.kk S.Xk', 'D - - F | - - ^Ab =G | ~G - - Eb | ~Eb . - -'),
 riff('Bb - d d | /C3 - d d | Bb - A - | Ab G F Eb', 'K.kh S.kk K.xK S123','F - - ~F | /C5 - - ~C5 | Bb - A - | =Ab =G F Eb'),
 riff('D - d d | d F - d | d d Ab G | - d Eb d', 'C.kk Sx.K k.Kk S.xk'),
 riff('D - d d | d F - d | d d C Eb | . d d d', 'K.kk Sx.K k.Kk S.Kk'),
 riff('Bb - - bb | bb - C3 - | - c3 c3 A | - - a a', 'K.xk S.Kx k.kk S.xk','F - - D | - - G - | - E - ^A | ~A - =G =E'),
 riff('D - d d | Eb - G - | /Ab - - - | . . d d', 'K.kk SKxK C.s. ..kk','F - - - | Eb - Bb3 - | /D - ~D - | . - - -')
]

# Broaden the beat. The second guitar takes thirds under the long line.
LIFT = [
 riff('D - d d | d - d d | D - d d | F - Eb -', 'C.kk K.kk S.hh K.x.','>A - - ~A | - G =F - | G - - A | - C5 - -'),
 riff('Bb - bb bb | bb - bb bb | F - f f | G - Ab -','K.kk K.kk S.hh K.x.', '/D5 - ~D5 - | - C5 =A - | Bb - A - | =G - - .'),
 riff('C3 - c3 c3 | c3 - c3 c3 | G - g g | A - Bb -', 'K.kk K.kk S.hh K.x.', 'G - - - | - D5 C5 - | >E5 - - D5 | ~D5 - =C5 -', 'E - - - | - Bb A - | C5 - - Bb | ~Bb - =A -'),
 riff('A - - - | A bb a g | a - a a | G F Eb Cs', 'K.h. S.kk K.xK S12S', 'A - ~A - | /Cs5 - A - | E5:D5 Cs5 A G | F E Eb Cs', 'E - ~E - | A - E - | Cs5:Bb A E D | Cs C Bb3 A3')
]

# The same pitches move back a sixteenth against a straight backbeat.
BACKBEAT = [
 riff('d d F - | d Ab - G | d d Eb - | d d D -', 'K.kX S.kK h.k. SkK.'),
 riff('d d F - | d Ab - G | d d C - | Bb - C3 -', 'K.kX S.kK h.k. S.Xk'),
 riff('d d F - | d Ab - G | d d Eb - | d d D -', 'K.kX S.kK h.k. SkK.', '- - A - | - C5 - Bb | - - G - | /A - - .'),
 riff('F - - d | Eb - - d | C - Cs - | D - - .', 'K.Xk S.xk K.K. S.34', 'C5 - ~C5 - | Bb - - . | G - A - | /D5 - ~D5 .'),
]
# The inner voice starts walking. Low D remains under the last two hits.
SIDE = [
 riff('g g G - | d d Bb - | g g G - | Bb A G F', 'C.kh S.K. K.k. SxK.'),
 riff('eb eb Eb - | bb bb Eb - | eb f g bb | C3 - Bb -', 'K.kh S.Kk K.k. S.K.'),
 riff('>d d f d | g d f d | C3 - Bb - | A - Ab -', 'K.kk S.kh K.xK S.xk','D - A3 - | D - F - | G - A - | /C5 - ~C5 -'),
 riff('>d d f d | g d f d | Bb A Ab G | F . d d', 'K.kk S.kh K.kk S.34', 'A - F - | D - F - | G F =E =D | A3 . - -'),
 riff('G - g g | - g Bb - | g g G - | Bb A G F', 'C.kh S.K. K.k. SxK.', 'G - - ~G | - F D - | G - - A | Bb - /C5 -'),
 riff('Eb - eb eb | - eb G - | eb f g bb | C3 - Bb -','K.kh S.Kk K.k. S.K.', '>Bb - ~Bb - | G - Bb - | C5 - Bb - | G - F -'),
 riff('D - d d | >d d d d | F - Ab G | d d Eb d', 'K.kk S.kh K.xk SkXk', 'A - ~A - | F - =E D | A - /C5 Bb | A - G -'),
 riff('D - d d | >d d d d | Bb C3 Bb A | Ab . Eb .','K.kk S.kh K1K2 S.3.', 'F - - - | D - - . | D5 C5 Bb A | ^Ab . Eb .'),
]

# Open chorus, followed by a low register answer in contrary motion.
RETURN = [
 riff('F - f f | - f C3 - | F - f f | c3 a f g','C.xk S.h. K.kk S.Xk','A - - C5 | - - =D5 - | /F5 - ~F5 - | E5:D5 C5 - -'),
 riff('Bb - bb bb | - bb F - | Bb - bb bb | c3 bb a g','K.xk S.h. K.kk S.Xk','D5 - ~D5 - | A - Bb - | G - - F | ~F - D -'),
 riff('G - g g | Bb - g g | C3 - c3 c3 | Bb - A -','K.kk S.kk K.kk S.K.', 'G - - A | Bb - /D5 - | E5 - D5:C5 - | Bb - A -', 'D - - F | G - Bb - | C5 - Bb:A - | G - E -'),
 riff('A - a a | . a a a | G - F - | Eb - Cs -', 'K.kK .kkk K.sK S123', 'E - ~E - | . Cs E A | >G - =F - | Eb - Cs -'),
]

# Pick noise and the roots answer each other in the space after each stop.
STOP = [
 riff('D - . d | d d F - | . d Ab G | - . d d','C..k K.K. S.kK ..kk'),
 riff('Eb - . eb | eb eb G - | . eb Bb A | - . eb eb','K..k K.K. S.kK ..kk'),
 riff('F - . f | f f Ab - | . f C3 Bb | - . f f','K..k K.K. S.kK ..kk'),
 riff('G - . g | g g /Ab - | A - . - | - . a a','K..k 1k2. C... ..34', 'G - . - | - - /Ab - | >A - ~A - | - . - -'),
]

# The bass runs uphill as the snare moves from half notes to quarters.
CLIMB = [
 riff('d d d d | F d f g | Ab - g g | F - eb eb', 'C.kk K.kk S.Xk K.kk', 'D - - - | ?D - F - | /Ab - - G | - - F -'),
 riff('eb eb f g | Ab g ab bb | C3 - bb bb | Ab - g g', 'K.kk K.kk S.Xk K.kk','Eb - - - | ?Eb - G - | /C5 - - Bb | - - G -'),
 riff('f f g a | Bb a bb c3 | D3 - c3 c3 | Bb - a a', 'K.kk S.kk K.Xk S.kk','F - F - | A - A - | /D5 - ~D5 - | Bb - A -'),
 riff('g g a bb | C3 bb c3 d3 | Eb3 - d3 d3 | C3 - bb bb', 'K.kk S.kk K.Xk S.kk', 'G - G - | C5 - D5 - | /Eb5 - ~Eb5 - | D5 - C5 -'),
 riff('Bb - d d | A - d d | Ab - d d | G - d d','C.kk S.kk S.kk S.kk','D5 - - F | C5 - - F | ^B - - D | Bb - - G'),
 riff('F - d d | Eb - d d | D - d d | Cs - d d','K.kk S.kk S.kk S.kk','A - - F | G - - Eb | F - - D | E - - Cs'),
 riff('C - c c | Cs - cs cs | D - d d | Eb - eb eb','K.kk S.kk S.kk S.kk','G3 - C - | A3 - Cs - | A3 - D - | Bb3 - Eb -'),
 riff('E - f g | /Ab - a bb | A . a a | . a a .', 'K.kk S.kk K.12 .34.', 'E - F G | /Ab - A Bb | A . A A | . A A .'),
]

# A break with picked harmonics and a response a sixth below the high notes.
GLASS = [
 riff('D - - - | - - - - | A - - - | - - D -','C... ..x. S... .x..', 'D - A - | D5 - F5 - | E5 - A - | ?E5 - D5 -', 'A3 - - - | F - - - | E - - - | - - - -'),
 riff('Bb - - - | - - - - | F - - - | - - Bb -','K... ..x. S... .x..', 'D - F - | Bb - D5 - | C5 - F - | ?C5 - Bb -', 'F3 - - - | D - - - | A3 - - - | - - - -'),
 riff('G - - - | - - - - | Eb - - - | - - F -', 'K... ..x. S... .x.k', 'Bb3 - D - | G - Bb - | G - Bb - | D5 - C5 -', 'G3 - - - | Bb3 - - - | Eb - - - | G - A -'),
 riff('A - - - | a - a a | A - g f | Eb D Cs -', 'K... h.kk S.kk 1234', 'A - ~A - | E - A - | /Cs5 - A F | E D Cs -'),
]

# Alternate picking in the pedals and triplet-like groups of three against four.
MOTOR = [
 riff('>d d d >d | d d >d d | >d d d >d | d d F Eb','Ck.k kk.k Sk.k kk.K'),
 riff('>d d d >d | d d >d d | >d d d >d | d d Ab G','Kk.k kk.k Sk.k kk.K'),
 riff('>c c c >c | c c >c c | >c c c >c | c c F Eb','Kk.k kk.k Sk.k kk.K'),
 riff('>bb bb bb A | a a Ab g | F - G - | Eb . d d', 'Kk.k k.kk S.K. S.34'),
 riff('>d d d >d | d d >d d | >d d d >d | d d F Eb','Ck.k Sk.k Kk.k Sk.K','>D - - A3 | - - D - | F - - D | - - A3 -'),
 riff('>d d d >d | d d >d d | >d d d >d | d d Ab G','Kk.k Sk.k Kk.k Sk.K','D - - A3 | - - D - | ^Ab - - G | - - F -'),
 riff('>c c c >c | c c >c c | >c c c >c | c c F Eb','Kk.k Sk.k Kk.k Sk.K','C - - G3 | - - C - | F - - Eb | - - C -'),
 riff('Bb - Bb A | - A Ab G | - - g g | F Eb D Cs', 'K.kK .kkK S.kk 123S', 'D - D C | - C B3 Bb3 | - - G3 A3 | D Eb F E'),
]

# The solo starts with a picked octave leap, then repeated hammer-ons and
# pull-offs. Leave holes for the response from the lower guitar.
SOLO = [
 riff('D - d d | d d F - | D - d d | Ab - G -', 'C.kk S.kh K.kk S.K.', 'D - D5 - | /F5 ~F5 - - | ?D5 . A G | F:E D - .'),
 riff('D - d d | d d C - | Bb - A - | Ab - G -','K.kk S.kh K.kx S.K.', 'A3 - A - | /C5 ~C5 - - | Bb A =G =F | =E Eb D Cs'),
 riff('D - d d | d d F - | D - d d | Ab - G -','K.kk S.kh K.kk S.K.', 'D A D5 F5 | =E5 =D5 A D5 | F5 =E5 =D5 A | /G5 - ~G5 -'),
 riff('Eb - eb eb | Bb - eb eb | Eb - G - | Bb - C3 -','K.kk S.kk K.Xk S1K2','F5:Eb5 D5 Bb G | Eb D Eb G | Bb D5 Eb5 =D5 | /F5 - ~F5 -'),
 riff('F - f f | f a c3 a | F - f f | c3 bb a g','C.kk S.kk K.kk S.Xk', 'A:C5 =A F:A =F | >C5 - ~C5 - | A:C5 =A F:A =F | >G - ~G -'),
 riff('G - g g | g bb d3 bb | G - g g | d3 c3 bb a','K.kk S.kk K.kk S.Xk', 'Bb:D5 =Bb G:Bb =G | >D5 - ~D5 - | A G =F D | /G - - .'),
 riff('Bb - bb bb | C3 - c3 c3 | D3 - d3 d3 | Eb3 - d3 c3', 'K.kk S.kk K.kk S.Kk','F G A Bb | G A Bb C5 | A Bb C5 D5 | G5 F5 Eb5 D5','D Eb F G | E F G A | F G A Bb | Eb5 D5 C5 Bb'),
 riff('A - a a | A - a a | A . a a | . a G Eb','K.kk S.kk C.12 .34K','Cs5 - ~Cs5 - | A E Cs A3 | >A . A A | . A G Eb'),
]
FINISH = [
 riff('D - d F | - d Ab G | - d d Eb | - . d d', 'C.xK S.kK x.kk S.xk','D - - F | - - /Ab =G | ~G - - Eb | ~Eb . - -','A3 - - C | - - Eb =D | ~D - - Bb3 | ~Bb3 . - -'),
 riff('D - d F | - d Ab G | - d d C | - Eb d d', 'K.xK S.kK x.kk S.Kk', 'D - - F | - - /G A | ~A - =G F | - =Eb - .'),
 riff('D - - - | - - - - | - - - - | - - - -', 'C... .... .... ....','>D5 - ~D5 - | ~D5 - ~D5 - | ^A - ~A - | =G =F =Eb =D', 'F - ~F - | ~F - ~F - | ?D - - - | . - - -'),
 riff('D - - - | - . - - | - - - - | . . d d', 'K... ...3 ..12 ..34', 'D - - - | =A3 . - - | - - - - | - - - -'),
]


# Full-speed exclusives. First the backbeat doubles, then a four-bar answer
# on open fifths. The string skips leave the fast notes to the lower guitar.
OVERDRIVE = [
 riff('D - d F | - d Ab G | d d d Eb | - d d d', 'C.S.KkSk K.S.K.Sk','>D - - F | - - Ab =G | ~G - - Eb | ~Eb - - .'),
 riff('D - d F | - d G A | d d d Bb | - A G F', 'K.S.KkSk K.S.K.Sk','A3 - - D | - - F G | ~G - - /D5 | ~D5 C5 Bb A'),
 riff('D - d F | - d Ab G | d d d Eb | - d d d', 'K.S.KkSk K.S.K.Sk'),
 riff('D - . d | d d F - | Ab - G - | Eb . Cs .', 'K.S.kkSk K.S.K.34'),
 riff('D - d d | d d A - | - d Bb - | A - G -','C.kk K.kh S.X. K.X.', '>D5 - ~D5 - | - . A - | - . F - | ~F - G -'),
 riff('Eb - eb eb | eb eb Bb - | - eb G - | F - Eb -','K.kk K.kh S.X. K.X.', '/Eb5 - ~Eb5 - | - . Bb - | - . G - | ~G - F -'),
 riff('C - c c | c c G - | - c Bb - | A - G -','K.kk K.kh S.X. K.X.', '/C5 - ~C5 - | - . G - | - . Eb - | ~Eb - F -'),
 riff('Cs - cs cs | E - e e | G - g g | Bb A Ab Eb','K.kk S.kk K.kk S123','Cs - E - | G - Bb - | /Cs5 - A - | G F E Eb'),
]
HIGHWIRE = [
 riff('d d d d | d d F - | Ab - d d | G - d d','Ckk. SkK. K.kk S.kk','D - A3 D | F:Eb D A - | /C5 ~C5 - A | Bb - G -'),
 riff('d d d d | d d Eb - | G - d d | F Eb Cs -','Kkk. SkK. K.kk SkK.', 'F - D F | G:F Eb Bb - | /D5 ~D5 - Bb | A G E -'),
 riff('g g g g | g g Bb - | D3 - g g | C3 - g g','Kkk. SkK. K.kk S.kk','G - D G | Bb:A G D5 - | /F5 ~F5 - D5 | Eb5 - C5 -'),
 riff('Bb - - bb | bb Bb - a | a A - g | g Eb - -','K..k SK.k kK.k kS34', 'D5 - A Bb | G C5 - G | F A - F | E /G - ~G'),
 riff('D - d d | d - d d | A - f - | G - a -','C.kk S.kk K.k. S.k.', 'F - A - | D5 - ~D5 - | ?A - =F - | D - /A -','D - F - | A - ~A - | ?F - =D - | A3 - /F -'),
 riff('Bb - bb bb | bb - bb bb | F - bb - | G - f -','K.kk S.kk K.k. S.k.', 'D - F - | Bb - ~Bb - | ?F - =D - | Bb3 - /F -','Bb3 - D - | F - ~F - | ?D - =Bb3 - | F3 - /D -'),
 riff('G - g g | g - g g | Bb - bb - | C3 - c3 -','K.kk S.kk K.k. S.k.', 'G - Bb - | D5 - ~D5 - | /F5 - D5 - | E5 - C5 -','D - G - | Bb - ~Bb - | /D5 - Bb - | C5 - A -'),
 riff('A - - - | . - a a | A . a a | A . . .','K.S. ..kk K.kk C...', 'Cs5 - ~Cs5 - | . - E A | A . E A | >A - - .'),
]

# The principal forms meet on four-bar boundaries. A stumble can delay the
# next change, so each arrangement also turns back on itself.
EARLY = CALL + SIDE + PICK + LIFT + RETURN + STOP + BACKBEAT + CALL[4:]
MIDDLE = DRIVE[:4] + CLIMB + BACKBEAT + LIFT + RETURN + SIDE[4:] + STOP + DRIVE[4:]
LATE = MOTOR + CALL[:4] + SOLO + DRIVE[4:] + LIFT + RETURN + CLIMB + MOTOR[4:] + GLASS + SIDE + BACKBEAT + CALL[4:]
TOP = (OVERDRIVE + HIGHWIRE + BACKBEAT + LIFT + RETURN + MOTOR + SIDE[4:] + CLIMB + CALL
       + STOP + GLASS + RETURN + MOTOR[4:] + SOLO + LIFT + PICK + HIGHWIRE[4:] + CALL[4:])
CHASE = [EARLY, MIDDLE, LATE, TOP]
TITLE = CALL + LIFT + RETURN + DRIVE[:4] + SOLO + FINISH

# No end-screen loop. Room to breathe after the final chord.
MEMORIAL = [
 riff('_D - - - | _A - - - | _F - - - | _C - - -', '.... .... .... ....', '*D - ~D - | *F - - ~F | *Ab - =G - | *Eb - - -', '*A3 - *F - | *D - *A3 - | *C - *Bb3 - | *G3 - *C -'),
 riff('_Bb - - - | _F - - - | _G - - - | _A - - -', '.... .... .... ....', '*D - ~D - | *A3 - *C - | *D - =Eb - | *E - *Cs -', '*F3 - *Bb3 - | *F3 - *A3 - | *G3 - *Bb3 - | *A3 - *E -'),
 riff('_D - - - | _F - - - | _Bb - - - | _C3 - _A -', '.... .... .... ....', '*D - *F - | *A - ~A - | /D5 - *C5 - | *G - *E -', '*F3 - *A3 - | *C - *F - | *Bb3 - *D - | *C - *A3 -'),
 riff('_D - - - | _A - - - | __D - - - | - - - -', '.... .... .... ....', '*D - ~D - | *A3 - *F - | *D - ~D - | - - - -', '*A3 - *F - | *D - *A3 - | *F3 - - - | - - - -'),
]
RECORD = [
 riff('D - d d | F - Ab G | A - - - | - - . -', 'C.kk S.xk C... ..12', '>D F A D5 | /F5 - Eb5 D5 | A - ~A - | ~A - - .'),
 riff('Bb - bb bb | F - f f | G - g g | A - A -','K.kk S.kk K.kk S.34', 'Bb - - A | F - - D | G - =A Bb | /Cs5 - ~Cs5 -', 'D - - F | D - - A3 | Bb3 - C D | E - - -'),
 riff('D - d d | F - f f | Bb - - - | C3 - A -', 'C.kk S.kk K.x. S.23', 'D5 - ~D5 - | A - C5 - | /F5 - ~F5 - | E5 - Cs5 -', 'F - - - | F - A - | D5 - ~D5 - | C5 - A -'),
 riff('D - - - | - - - - | . - - - | - - - -', 'C... .... .... ....', '>D5 - ~D5 - | ~D5 - *A - | *D - ~D - | - - - -', 'Fs - ~Fs - | *A - *Fs - | *A3 - - - | - - - -'),
]
