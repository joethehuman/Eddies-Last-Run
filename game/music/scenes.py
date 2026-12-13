"""Four film cues timed in display refreshes. A soft rest follows Eddie's reply."""
from voices import Tone, cut, drums, frame, midi


class Cue:
    def __init__(self, length):
        self.end = length
        self.notes = {}

    def put(self, t, voice, event):
        assert 0 <= t < self.end
        row = self.notes.setdefault(t, [None]*4)
        assert row[voice] is None, (t, voice)
        row[voice] = event

    def high(self, t, note, env=0x57, duty=2):
        self.put(t, 1, Tone(midi(note,4), env, duty))

    def echo(self, t, note, env=0x36):
        self.put(t, 0, Tone(midi(note,4), env, 1))

    def bass(self, t, note, gate=110, level=0x20):
        self.put(t, 2, Tone(midi(note)+12, level, gate=gate))

    def drum(self, t, code):
        pulse, noise = drums(code)
        if pulse:
            self.put(t, 0, pulse._replace(env=pulse.env-0x20))
        self.put(t, 3, (noise[0]-0x20, noise[1], noise[2]))

    def shake(self, t, note):
        for i, cents in enumerate((.14, -.12, .10, -.08, 0)):
            self.put(t+3*i, 1, Tone(midi(note,4)+cents, -1))

    def end_notes(self, t):
        for ch in range(3):
            self.put(t, ch, cut())

    def commands(self):
        return [(t, frame(*self.notes[t])) for t in sorted(self.notes)]


def opening():
    gate, question, reply, choice = [Cue(n) for n in (237, 222, 180, 272)]

    # The upper pulse plays through the space between the falling echoes.
    gate.bass(4,'D',190)
    gate.high(4,'D')
    gate.echo(19,'A3',0x34)
    gate.shake(25,'D')
    gate.bass(49,'D',175,0x40)
    gate.high(49,'F',0x47,1)
    gate.echo(64,'D',0x37)
    gate.high(79,'Ab',0x35,1)
    gate.high(94,'G')
    gate.bass(94,'C',180)
    gate.echo(109,'Eb')
    gate.shake(117,'G')
    gate.bass(139,'C',131,0x40)
    gate.high(139,'D',0x46)
    gate.echo(154,'A3')
    gate.bass(169,'Eb',165,0x40)
    gate.high(169,'Eb',0x46,1)
    gate.echo(184,'Bb3')
    gate.high(199,'D',0x47)
    gate.echo(205,'A3',0x26)

    question.bass(4,'Bb',156)
    question.high(4,'F',0x47,1)
    question.echo(18,'D',0x36)
    question.high(32,'A')
    question.shake(44,'A')
    question.bass(45,'F',172,0x40)
    question.echo(57,'F',0x37)
    question.high(74,'G',0x47,1)
    question.put(68,3,(0x32,0x47,14))
    question.put(95,3,(0x22,0x48,12))
    question.bass(88,'G',145)
    question.echo(88,'D')
    question.high(102,'Bb3',0x47)
    question.echo(116,'G3')
    question.bass(123,'D',81,0x40)
    question.high(130,'D',0x46,1)
    question.bass(144,'A',165,0x40)
    question.echo(144,'A3',0x34)
    question.high(158,'E',0x47)
    question.high(186,'Cs',0x36,1)
    question.echo(200,'A3')

    # Expose the hand-off. No drums or bass on "Buying time."
    reply.high(7,'D',0x57)
    reply.shake(30,'D')
    reply.echo(30,'A3',0x47)
    reply.echo(52,'F3',0x37)
    reply.high(67,'F',0x57,1)
    reply.echo(87,'D')
    reply.high(107,'Eb',0x36)
    reply.high(127,'D',0x57)
    reply.shake(141,'D')
    reply.echo(127,'A3',0x36)
    reply.end_notes(169)

    # A muffled roll after the lightning. Open the bass and close the
    # distance between strokes. The last C sharp pulls toward the road.
    choice.bass(4,'D',206)
    choice.high(4,'D',0x57)
    choice.put(26,3,(0x72,0x56,38))
    choice.bass(49,'D',62,0x40)
    choice.put(36,3,(0x53,0x73,54))
    choice.echo(22,'A3',0x34)
    choice.high(49,'F',0x47,1)
    choice.bass(64,'Bb',154)
    choice.drum(64,'K')
    choice.high(79,'Ab',0x43,1)
    choice.high(94,'G',0x55)
    choice.drum(94,'3')
    choice.bass(108,'C',134)
    choice.drum(108,'K')
    choice.echo(122,'G3')
    choice.high(136,'Eb',0x45,1)
    choice.drum(136,'2')
    choice.bass(150,'D',106,0x20)
    choice.high(150,'D',0x54)
    choice.drum(150,'C')
    choice.echo(164,'A3',0x44)
    choice.bass(178,'Eb',85)
    choice.high(178,'G',0x53,1)
    choice.drum(178,'K')
    choice.drum(192,'1')
    choice.bass(199,'A',75)
    choice.high(199,'A',0x54)
    for t,k in ((199,'K'),(206,'2'),(213,'3'),(220,'K')):
        choice.drum(t,k)
    choice.put(228,3,(0x73,0x65,33))
    choice.bass(228,'A',67,0x20)
    choice.echo(228,'E',0x53)
    choice.high(228,'Bb',0x53,1)
    choice.high(242,'A',0x54)
    choice.drum(242,'S')
    choice.bass(248,'A',70)
    choice.drum(249,'2')
    choice.drum(256,'3')
    choice.high(255,'Cs5',0x54)
    choice.drum(263,'4')
    return [s.commands() for s in (gate, question, reply, choice)]
