"""Reads FastTracker II modules (.xm), the songs on the game's music cartridges.

  python module.py song.xm                 what is in it, and how long it plays
  python module.py song.xm song.wav [s]    plays it into a sound file (the first s seconds), to hear it without the game

from_recording() turns any sound file into a module that plays it unchanged (needs ffmpeg).

info() gives the numbers the game keeps next to a song (its duration ignores tempo changes, so ours does too). The player is a plain one: good for judging a song, not a copy of the game's."""
import struct, sys, subprocess, unicodedata
import numpy as np

class Song:
    def __init__(s, b):
        if b[:17] != b'Extended Module: ': raise ValueError('not an .xm module')
        s.title = b[17:37].split(b'\0')[0].decode('latin1').strip(); size, s.length, s.restart, s.channels, np_, ni, flags, s.speed, s.bpm = struct.unpack_from('<I8H', b, 60)
        s.linear = flags & 1; s.order = list(b[80:80+s.length]); q = 60 + size; s.patterns = []; s.instruments = []
        for _ in range(np_):
            h, _, rows, n = struct.unpack_from('<IBHH', b, q); q += h; e = q + n; cells = np.zeros((rows, s.channels, 5), int); i = 0
            while q < e:
                m = b[q]
                if m & 128: q += 1
                else: m = 31
                for j in range(5):
                    if m >> j & 1: cells[i // s.channels, i % s.channels, j] = b[q]; q += 1
                i += 1
            s.patterns.append(cells)
        while len(s.patterns) <= max(s.order): s.patterns.append(np.zeros((64, s.channels, 5), int))
        for _ in range(ni):
            n, = struct.unpack_from('<I', b, q); ns, = struct.unpack_from('<H', b, q+27); ins = dict(name=b[q+4:q+26].split(b'\0')[0].decode('latin1'), samples=[], map=[0]*96, env=None, fade=0)
            if ns:
                x = b[q+33:q+n].ljust(214, b'\0'); ins['map'] = list(x[:96]); pts = struct.unpack_from('<24H', x, 96); k = x[192]; sus, l0, l1 = x[194:197]; t = x[200]; ins['fade'], = struct.unpack_from('<H', x, 206)
                if t & 1 and k: ins['env'] = dict(x=pts[:2*k:2], y=pts[1:2*k:2], sus=pts[2*min(sus, 11)] if t & 2 else None, loop=(pts[2*min(l0, 11)], pts[2*min(l1, 11)]) if t & 4 else None)
                hs, = struct.unpack_from('<I', b, q+29)
            q += n; heads = [struct.unpack_from('<IIIBbBBb', b, q + hs*i) for i in range(ns)]; q += hs*ns if ns else 0
            for n, a, l, vol, fine, typ, pan, rel in heads:
                w = 2 if typ & 16 else 1; d = np.cumsum(np.frombuffer(b[q:q + n//w*w], '<i2' if w == 2 else 'i1').astype(np.int64)); q += n
                pcm = ((d + (1 << 8*w-1)) % (1 << 8*w) - (1 << 8*w-1)) / (1 << 8*w-1); a, l = a//w, l//w; loop = typ & 3 if l > 1 else 0
                if loop == 2: pcm = np.concatenate([pcm[:a+l], pcm[a:a+l][::-1]]); l *= 2          # there and back again, laid out in a row
                ins['samples'].append(dict(pcm=pcm.astype('f4'), start=a, len=l if loop else 0, vol=vol, fine=fine, pan=pan, rel=rel))
            s.instruments.append(ins)
        s.end = q
    def walk(s):
        """every row once, in playing order: pattern row, ticks, seconds per tick; stops where the song would start over"""
        at, row, speed, bpm, seen = 0, 0, s.speed, s.bpm, set()
        while at < len(s.order) and (at, row) not in seen:
            seen.add((at, row)); cells = s.patterns[s.order[at]][row]; to = None
            for _, _, _, f, p in cells:
                if f == 15 and p: speed, bpm = (p, bpm) if p < 32 else (speed, p)
                elif f == 13: to = (at+1, (p >> 4)*10 + (p & 15))
                elif f == 11: to = (p, to[1] if to else 0)
            yield cells, speed, 2.5/bpm
            at, row = to or ((at, row+1) if row+1 < len(s.patterns[s.order[at]]) else (at+1, 0))
            if at < len(s.order) and row >= len(s.patterns[s.order[at]]): row = 0
    def info(s):
        c = [p for p in s.patterns]
        return dict(ChannelCount=s.channels, PatternCount=len(c), OrderLength=s.length, InstrumentCount=len(s.instruments), DefaultBPM=s.bpm, DefaultSpeed=s.speed, TotalOrderRows=sum(len(s.patterns[o]) for o in s.order),
            DurationSeconds=sum(len(s.patterns[o]) for o in s.order)*s.speed*2.5/s.bpm, TotalNoteCount=sum(int(((p[:, :, 0] > 0) & (p[:, :, 0] < 97)).sum()) for p in c), TotalEffectCount=sum(int(((p[:, :, 3] > 0) | (p[:, :, 4] > 0)).sum()) for p in c),
            SampleCount=sum(len(i['samples']) for i in s.instruments))
    def render(s, seconds=1e9, rate=44100, solo=None):
        """-> (samples, 2) floats; 1.0 is one channel at full volume"""
        class Ch: pass
        chs = []
        for _ in range(s.channels): c = Ch(); c.smp = c.ins = None; c.pos = c.note = c.goal = c.vol = c.vib = c.off = 0; c.pan = 128; c.mem = {}; c.fade = 1.; c.env = 0; chs.append(c)
        out = []; done = 0
        for cells, ticks, sec in s.walk():
            if done > seconds*rate: break
            n = int(rate*sec)
            for c, (note, ins, vc, f, p) in zip(chs, cells):
                c.arp = c.cut = 0; c.row = (f, p); c.vc = vc
                if p: c.mem[f] = p
                if ins and ins <= len(s.instruments) and s.instruments[ins-1]['samples']: c.next = s.instruments[ins-1]
                elif ins: c.next = None
                if note == 97: c.off = 1; c.fade = c.fade if c.ins and c.ins['env'] else 0
                elif note and getattr(c, 'next', None):
                    i = c.next; m = i['samples'][min(i['map'][note-1], len(i['samples'])-1)]; pitch = note - 1 + m['rel'] + m['fine']/128
                    if f in (3, 5) and c.smp: c.goal = pitch
                    else: c.smp, c.ins, c.note, c.goal, c.pos, c.vib = m, i, pitch, pitch, 0., 0
                if ins and c.smp: c.vol, c.pan, c.off, c.fade, c.env = c.smp['vol'], c.smp['pan'], 0, 1., 0
                if 0x10 <= vc <= 0x50: c.vol = vc - 0x10
                elif vc >> 4 == 12: c.pan = (vc & 15)*17
                if f == 12: c.vol = min(p, 64)
                elif f == 8: c.pan = p
                elif f == 9 and note: c.pos = float(c.mem.get(9, 0)*256)
                elif f == 14 and p >> 4 == 10: c.vol = min(64, c.vol + (p & 15))
                elif f == 14 and p >> 4 == 11: c.vol = max(0, c.vol - (p & 15))
            for t in range(ticks):
                mix = np.zeros((n, 2), 'f4')
                for k, c in enumerate(chs):
                    f, p = c.row; q = c.mem.get(f, 0); bend = 0
                    if t:
                        if f == 1: c.note += q/16
                        elif f == 2: c.note -= q/16
                        if f in (3, 5): r = c.mem.get(3, 0)/16; c.note = min(c.goal, c.note+r) if c.note < c.goal else max(c.goal, c.note-r)
                        if f in (4, 6): v = c.mem.get(4, 0); c.vib += v >> 4
                        if f in (5, 6, 10): c.vol = min(64, max(0, c.vol + ((q >> 4) or -(q & 15))))
                        if f == 14 and p >> 4 == 9 and p & 15 and t % (p & 15) == 0: c.pos = 0.
                    if f in (4, 6): bend = np.sin(c.vib*np.pi/32)*(c.mem.get(4, 0) & 15)/8
                    if f == 0 and p: bend = (0, p >> 4, p & 15)[t % 3]
                    e = c.ins['env'] if c.ins else None; gain = c.vol/64*c.fade
                    if e:
                        gain *= np.interp(c.env, e['x'], e['y'])/64
                        if not (e['sus'] == c.env and not c.off): c.env = e['loop'][0] if e['loop'] and c.env >= e['loop'][1] else c.env + 1
                        if c.off: c.fade = max(0, c.fade - c.ins['fade']/32768)
                    if not c.smp: continue
                    m = c.smp; pcm = m['pcm']; step = 8363*2**((c.note + bend - 48)/12)/rate; w = c.pos + step*np.arange(n); c.pos += step*n
                    if m['len']: end = m['start'] + m['len']; w = np.where(w >= end, m['start'] + (w - m['start']) % m['len'], w)
                    if (solo is not None and k not in solo) or gain <= 0 or w[0] >= len(pcm)-1: continue
                    i = w.astype(int); g = w - i; ok = i < len(pcm) - (0 if m['len'] else 1); i = np.minimum(i, len(pcm)-1); j = i + 1; j = np.where(j >= len(pcm), m['start'] if m['len'] else len(pcm)-1, j)
                    y = (pcm[i]*(1-g) + pcm[j]*g)*ok*gain; r = c.pan/255; mix[:, 0] += y*np.sqrt(1-r); mix[:, 1] += y*np.sqrt(r)
                out.append(mix); done += n
        return np.concatenate(out)
def write(title, patterns, order, instruments, speed=6, bpm=125):
    """-> an .xm module. patterns: arrays (rows, channels, 5) of note, instrument, volume column, effect, value; instruments: dicts with name, pcm (floats),
    tone (semitones above 8363 Hz at which it was sampled for C-4), and if wanted loop (start, length), volume, pan"""
    s = lambda t, k: unicodedata.normalize('NFKD', t).encode('ascii', 'ignore')[:k].ljust(k, b'\0'); ch = patterns[0].shape[1]
    assert ch % 2 == 0 and ch <= 32 and len(patterns) <= 256 and len(order) <= 256 and len(instruments) <= 128
    d = [b'Extended Module: ' + s(title, 20) + b'\x1a' + s('TLC cartridges', 20) + struct.pack('<H', 0x0104), struct.pack('<I8H', 276, len(order), 0, ch, len(patterns), len(instruments), 1, speed, bpm) + bytes(order).ljust(256, b'\0')]
    for p in patterns:
        assert len(p) <= 256; b = bytearray()
        for cell in p.reshape(-1, 5).tolist():
            m = sum(1 << j for j, v in enumerate(cell) if v)
            if m & 16 or m & 8: m |= 24                                    # effect and value always together
            b.append(128 | m); b.extend(v for j, v in enumerate(cell) if m >> j & 1)
        assert len(b) < 65536; d.append(struct.pack('<IBHH', 9, 0, len(p), len(b)) + b)
    for i in instruments:
        pcm = np.round(np.clip(i['pcm'], -1, 1)*32767).astype(np.int32); a, l = i.get('loop') or (0, 0)
        d.append(struct.pack('<I', 263) + s(i['name'], 22) + struct.pack('<BH', 0, 1) + struct.pack('<I', 40) + bytes(96 + 96 + 14 + 2 + 22))
        d.append(struct.pack('<IIIBbBBbB', len(pcm)*2, a*2, l*2, i.get('volume', 64), 0, 0x10 | bool(l), i.get('pan', 128), i['tone'], 0) + s(i['name'], 22) + np.diff(pcm, prepend=0).astype('<i2').tobytes())
    return b''.join(d)
PIECE, FADE = 17.5, .03                                                  # seconds per piece, seconds of overlap
def from_recording(path, title, louder=0):
    """A sound file cut into pieces of 17.5 s, left and right on channels of their own. The pieces overlap a little and take turns on two sets of
    channels: one fades out as the next fades in, and together they are the recording again. 25 kHz is an exact pitch of the format, so nothing drifts;
    recordings with much above 12.5 kHz, such as loud cymbals, get 33 kHz, which is another.
    Every voice sounds twice, which brings a recording to the loudness of the game's own songs without touching its dynamics.
    louder: decibels on top of that; only the peaks that no longer fit are turned down, smoothly, so nothing is cut off.
    -> (module, the recording as stored: (samples, 2) floats, its rate)"""
    from scipy.signal import resample
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', '44100', '-'], capture_output=True)
    if raw.returncode: raise ValueError(raw.stderr.decode(errors='replace'))
    x = np.frombuffer(raw.stdout, '<f4').reshape(-1, 2).astype('f8'); pad = 44100 - len(x) % 44100; x = np.concatenate([x, np.zeros((pad, 2))]); secs = len(x)//44100
    power = np.abs(np.fft.rfft(x.sum(1)))**2; high = power[int(12500*secs):].sum()/power.sum(); tone = 24 if high > .001 else 19; rate = 8363*2**(tone/12); x = np.stack([resample(x[:, c], round(secs*rate)) for c in (0, 1)], 1); x *= .985/np.abs(x).max()
    if louder:
        from scipy.ndimage import minimum_filter1d, convolve1d
        x *= 10**(louder/20); w = int(.06*rate); need = np.minimum(1, .985/np.maximum(np.abs(x).max(1), 1e-9)); bell = np.hanning(2*w+3)[1:-1]
        x *= convolve1d(minimum_filter1d(need, 2*w+1), bell/bell.sum())[:, None]
    n = int(np.ceil(secs/PIECE)); fade = int(FADE*rate); up = np.linspace(0, 1, fade)
    if n > 64: raise ValueError('too long: at most 18 minutes')
    s = lambda t, k: unicodedata.normalize('NFKD', t).encode('ascii', 'ignore')[:k].ljust(k, b'\0'); speed = 7; rows = round(PIECE*50/speed)      # 125 BPM is 50 ticks a second
    d = [b'Extended Module: ' + s(title, 20) + b'\x1a' + s('TLC cartridges', 20) + struct.pack('<H', 0x0104), struct.pack('<I8H', 276, n, 0, 8, n, 2*n, 1, speed, 125) + bytes(range(n)).ljust(256, b'\0')]
    for i in range(n):
        r = rows if i < n-1 else int(np.ceil((secs - PIECE*i)*50/speed)) + 1; first = b''.join(bytes([0x83, 49, 1 + 2*i + c % 2]) if c//4 == i % 2 else b'\x80' for c in range(8))
        p = first + b'\x80'*8*(r-1); d.append(struct.pack('<IBHH', 9, 0, r, len(p)) + p)
    for i in range(n):
        a, b = round(i*PIECE*rate), round((i+1)*PIECE*rate) + fade; y = x[a:b].copy()
        if i: y[:fade] *= up[:len(y), None]
        if i < n-1: y[-(len(y) - (b - fade - a)):] *= 1 - up[:len(y) - (b - fade - a), None]
        for c in (0, 1):
            pcm = np.round(y[:, c]*32767).astype(np.int32); name = f'{title[:14]} {i+1}{"LR"[c]}'
            d.append(struct.pack('<I', 263) + s(name, 22) + struct.pack('<BH', 0, 1) + struct.pack('<I', 40) + bytes(96 + 96 + 14 + 2 + 22))
            d.append(struct.pack('<IIIBbBBbB', len(pcm)*2, 0, 0, 64, 0, 0x10, 255*c, tone, 0) + s(name, 22) + np.diff(pcm, prepend=0).astype('<i2').tobytes())
    return b''.join(d), x, rate
if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    s = Song(open(sys.argv[1], 'rb').read()); print(s.title, *(f'  {k} = {v if isinstance(v, int) else round(v, 1)}' for k, v in s.info().items()), sep='\n')
    if len(sys.argv) > 2:
        from scipy.io import wavfile
        a = s.render(float(sys.argv[3]) if len(sys.argv) > 3 else 1e9); wavfile.write(sys.argv[2], 44100, (a/np.abs(a).max()*.89*32767).astype('i2'))
