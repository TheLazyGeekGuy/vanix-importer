"""Documented Yamaha PLG150-AN/AN200 adapters and AN1xEdit layouts.

See FORMAT-NOTES.md for byte maps and fidelity boundaries.
"""
from collections import Counter

class NoVoice(ValueError):
    def __init__(self, status, message):
        self.status=status
        super().__init__(message)

def block(frame):
    f=bytes(x for x in frame if x<248)
    if len(f)<11 or f[:2]!=b'\xf0\x43' or f[2]>>4!=0 or f[3]!=92:
        return None
    payload=f[9:-2]
    if f[-1]!=247 or any(x>127 for x in f[1:-1]) or len(payload)!=128*f[4]+f[5] or sum(f[4:-1])&127:
        raise ValueError('bad checksum, framing or byte count')
    return tuple(f[6:9]),payload

def adapt_scene(source, warnings):
    if len(source)!=122:raise ValueError('expected 122-byte PLG scene')
    scene=bytearray(source[:116])
    # Slot 16 is reserved on PLG, but a real matrix slot on AN1x.
    scene[113:116]=bytes([0,0,64])
    for i in range(68,113,3):
        if scene[i] and scene[i+1]>36:
            warnings.add('PLG-only matrix destinations disabled')
            scene[i:i+3]=bytes([0,0,64])
    if scene[23]>(3 if scene[15]==0 else 4):
        warnings.add('PLG VCO1 additional waveform approximated by saw')
        scene[23]=0
    if scene[32]>3:
        warnings.add('PLG VCO2 triangle/sine approximated by saw')
        scene[32]=0
    shift=source[117]-64
    if shift:
        for i in (24,33):
            pitch=scene[i]+12*shift
            if not 0<=pitch<=127:warnings.add('octave shift clipped at oscillator pitch range')
            scene[i]=max(0,min(127,pitch))
    if source[118]:warnings.add('PLG pitch-envelope attack unavailable on AN1x')
    if source[120]:warnings.add('PLG LFO2 waveform/routing unavailable on AN1x')
    if source[121]!=3:warnings.add('PLG FM algorithm unavailable on AN1x')
    return scene

def modify_scene(scene, mod, warnings):
    if len(mod)!=24:raise ValueError('expected 24-byte AN200 scene overlay')
    # AN200 tables 1-10/1-11 -> AN1x scene table 1-4 (hex offsets).
    for source,target,size in [(0,0x0a,2),(2,0x3a,4),(6,0x2d,4),(10,0x07,1),
                               (11,0x10,1),(12,0x14,1),(13,0x2c,1),(14,0x32,1),
                               (15,0x33,1),(16,0x34,1),(17,0x35,2),(20,0x3f,1)]:
        scene[target:target+size]=mod[source:source+size]
    balance=mod[19]
    # Left is VCO1 only, right is VCO2 only; ring/noise are independent.
    # Retain base levels at center. The linear taper has not been measured.
    if balance<64:scene[0x2a]=round(scene[0x2a]*balance/64)
    elif balance>64:scene[0x29]=round(scene[0x29]*(127-balance)/63)
    if balance!=64:
        warnings.add('AN200 VCO balance approximated with unmeasured linear attenuation')
    if mod[21]!=64 or mod[22] or mod[23]:
        warnings.add('AN200 scene pan/effect send/effect macro unavailable on AN1x')
    return scene

def adapt_voice(payload, overlays, warnings):
    if len(payload) not in (1832,1864):raise ValueError('unexpected PLG/AN200 voice size')
    is_an200=len(payload)==1864
    common=bytearray(payload[:1640])
    common[11]=1;common[13:15]=b'\0\0'
    common[20:26]=bytes([0,0,64,0,0,64])
    common[26]=13  # AN1x and PLG: Guitar Amp Simulator.
    if common[27]:warnings.add('PLG output gain has no AN1x equivalent')
    common[27]=0
    # Delay/reverb absent on the board: bypass returns and initialize reserves.
    common[47:80]=bytes(33)
    if is_an200:
        common[18]=60;common[19]=0
        common[80:92]=bytes(12)
        warnings.add('AN200 rhythm tracks/effect engine and scene morph are not reproduced')
    for i in (96,98,100,102):
        if common[i]>44:
            common[i]=0;warnings.add('PLG-only Free EG destination disabled')
    scene=adapt_scene(payload[1640:1762],warnings)
    scenes=[bytearray(scene),bytearray(scene)]
    if is_an200:
        for index,address in enumerate((64,65)):
            if address in overlays:modify_scene(scenes[index],overlays[address],warnings)
        warnings.add('AN200 scene control is fixed to scene 1; scene 2 is retained')
    seq=bytearray(payload[1762:1832])
    if is_an200:
        seq[2:6]=bytes(4)
        for step in range(16):
            gate=seq[38+step]+128*payload[1832+step]
            if gate>127:warnings.add('AN200 extended gate times clipped to AN1x range')
            seq[38+step]=min(127,gate)
            if payload[1848+step]:seq[22+step]=0
    return bytes(common+scenes[0]+scenes[1]+seq)

def editor(data):
    """Fixed 9014-byte header, compressed 8-bit EG and trailing patterns."""
    from convert_batch import bulk
    warnings=set();result=[]
    if data.startswith(b'0.93\0') and len(data)==46582:
        count,stride,scene_size=32,1104,116
    elif data.startswith((b'1.00b\0',b'0.93\0')) and len(data) in (159286,226230,227766):
        count=128;scene_size=122 if len(data)==227766 else 116
        stride=872+2*scene_size
    else:raise NoVoice('unsupported','unrecognized AN1xEdit container layout')
    tail=9014+count*stride
    for slot in range(count):
        i=9014+slot*stride;b=data[i:i+stride]
        eg=bytes(v for x in b[104:872] for v in (x>>7,x&127))
        common=b[:104]+eg;seq=data[tail+slot*70:tail+(slot+1)*70]
        if scene_size==122:
            local=set()
            scenes=[adapt_scene(b[872+s*122:872+(s+1)*122],local) for s in range(2)]
            warnings.update(local)
            raw=common+bytes(scenes[0])+bytes(scenes[1])+seq
            warnings.add('extended editor scene fields adapted to AN1x')
        else:raw=common+b[872:]+seq
        if len(raw)!=1942 or any(x>127 for x in raw):
            warnings.add(f'corrupt voice slot {slot+1} skipped');continue
        result.append((slot,raw))
    extra=b''
    for slot in range(128):
        pattern=data[26+slot*70:26+(slot+1)*70]
        if len(pattern)==70 and all(v<128 for v in pattern):extra+=bulk([1,slot,0],pattern)
        else:warnings.add(f'corrupt user pattern {slot+1} skipped')
    system=data[8986:9014]
    if all(v<128 for v in system):extra+=bulk([0,0,0],system)
    else:warnings.add('corrupt system block skipped')
    return result,extra,sorted(warnings)

def decode(path):
    from convert_batch import midi,sysex,voices,bulk
    data=path.read_bytes()
    if data.startswith((b'1.00b\0',b'0.93\0')):return editor(data)
    frames=midi(data) if data.startswith(b'MThd') else sysex(data)
    valid=[];warnings=set();plg={};overlays={};extra=b'';foreign=Counter()
    for frame in frames:
        try:parsed=block(frame)
        except ValueError:
            warnings.add('corrupt SysEx block skipped');continue
        if parsed is None:
            if len(frame)>3:foreign[frame[3]]+=1
            continue
        address,payload=parsed;high,slot,low=address
        valid.append(frame)
        if high==32 and low==0:plg[slot]=payload
        elif high in (34,64,65) and low==0:overlays.setdefault(slot,{})[high]=payload
        elif high in (0,1):extra+=bulk(address,payload)
    if plg:
        out=[]
        for slot,payload in sorted(plg.items()):
            out.append((slot,adapt_voice(payload,overlays.get(slot,{}),warnings)))
        warnings.add('PLG/AN200 adaptation: sound equivalence requires listening validation')
        if foreign:warnings.add('non-AN1x device blocks retained only in original source')
        return out,extra,sorted(warnings)
    try:return voices(valid),extra,sorted(warnings)
    except ValueError as e:
        if warnings:raise NoVoice('damaged',str(e)+'; '+', '.join(sorted(warnings)))
        if valid:raise NoVoice('incomplete-voice','partial voice dump without all required blocks')
        if frames:raise NoVoice('host-data','other synth/host data; no standalone AN1x voice dump')
        if data.startswith(b'MThd'):raise NoVoice('sequence-only','MIDI notes/controllers without voice SysEx')
        raise NoVoice('unsupported','unrecognized format without AN1x voice data')
