"""Conservative v2 identity: preserve frame order and every unknown extension."""
import base64,hashlib,json
from legacy_formats import block
from convert_batch import sysex

DESCRIPTIVE={
 'metadata':{'name','author','comments','categories','tags','createdAt','modifiedAt'},
 'origin':{'slot','sourceFile','bank','collectionId'},
 'collection':{'id','name'}}
ROOT={'format','version','kind','id','revision','metadata','origin','collection','sound'}

def identity_hash(data):return hashlib.sha256(data).hexdigest()

def canonical_identity(document):
    sound=document['sound']
    if sound['encoding']!='an1x-sysex':raise ValueError('unsupported sound encoding')
    data=base64.b64decode(sound['data'],validate=True)
    extras={k:v for k,v in document.items() if k not in ROOT}
    for section,ignored in DESCRIPTIVE.items():
        value=document.get(section,{})
        if not isinstance(value,dict):raise ValueError('invalid '+section)
        remaining={k:v for k,v in value.items() if k not in ignored}
        if remaining:extras[section]=remaining
    extensions={k:v for k,v in sound.items() if k not in {'encoding','data','sha256'}}
    opaque=bool(extras or extensions)
    # Extended checksums have a different native algorithm. Such documents
    # are kept opaque, never normalized, and gated by the native validator.
    if not extensions and hashlib.sha256(data).hexdigest()!=sound.get('sha256'):
        raise ValueError('sound hash mismatch')
    frames=sysex(data)
    if sum(map(len,frames))!=len(data):raise ValueError('unparsed bytes outside SysEx')
    entries=[];voice=None
    for frame in frames:
        if any(v>=128 for v in frame[1:-1]):raise ValueError('non-seven-bit bulk data')
        parsed=block(frame)
        if parsed is None:raise ValueError('unsupported MIDI message')
        address,payload=parsed
        known=(address[0]==17 and address[2]==0 and len(payload)==1942 or
               address[0]==1 and address[2]==0 and len(payload)==70 or
               address==(0,0,0) and len(payload)==28)
        if not known:opaque=True
        if address[0]==17 and address[2]==0:
            if voice is not None or len(payload)!=1942:raise ValueError('expected one complete voice')
            voice=payload;address=(17,0,0);payload=bytes(11)+payload[11:]
        entries.append((address,payload))
    if voice is None:raise ValueError('missing voice')
    envelope={'format':document.get('format'),'version':document.get('version'),
              'kind':document.get('kind'),'encoding':sound['encoding'],'extensions':extras}
    if opaque:
        # Literal sound representation includes its extensions and checksum.
        envelope['opaqueSound']=sound
        identity=json.dumps(envelope,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    else:
        prefix=json.dumps(envelope,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        identity=bytearray(len(prefix).to_bytes(4,'big')+prefix)
        for address,payload in entries:
            identity.extend(bytes(address));identity.extend(len(payload).to_bytes(4,'big'));identity.extend(payload)
        identity=bytes(identity)
    return identity,voice
