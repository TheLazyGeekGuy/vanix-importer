"""Conservative, standard-library validator for the voice presets we export.

This is our implementation, not the vendor's complete schema. Extended controls
and bank documents fail closed. Optional native validation is separately reported.
"""
import base64,hashlib,json,re,unicodedata
from datetime import datetime
from pathlib import Path
from dedup_identity import canonical_identity
from preset_text import sanitize_preset
from vanix_categories import NATIVE_CATEGORIES
import copy

UUID=re.compile(r'^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$')

def require(condition,message):
    if not condition:raise ValueError(message)

def text(value,limit,label,required=False):
    require(isinstance(value,str),'Invalid '+label)
    require(len(value.encode('utf-16-le'))//2<=limit and (not required or bool(value.strip())),'Invalid '+label)
    require(not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]',value),'Invalid '+label)

def identity(value,label):require(isinstance(value,str) and UUID.fullmatch(value),'Invalid '+label)

def date(value,label):
    if value is None:return
    require(isinstance(value,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z',value),'Invalid '+label)
    datetime.strptime(value,'%Y-%m-%dT%H:%M:%S.%fZ')

def string_list(value,label):
    require(isinstance(value,list) and len(value)<=32,'Invalid '+label)
    for item in value:text(item,40,label,True)
    normalized=[unicodedata.normalize('NFKC',v).lower() for v in value]
    require(len(set(normalized))==len(value),'Duplicate '+label)

def validate(doc):
    require(isinstance(doc,dict),'Invalid preset document')
    require(doc.get('format')=='isla.vanix.preset' and type(doc.get('version')) is int and doc['version']==1,'Unsupported format/version')
    require(doc.get('kind')=='voice','Portable validation supports voice presets only')
    identity(doc.get('id'),'preset ID');identity(doc.get('revision'),'preset revision')
    metadata=doc.get('metadata');require(isinstance(metadata,dict),'Invalid metadata')
    for key,limit,required in [('name',128,True),('author',160,False),('comments',8192,False)]:text(metadata.get(key),limit,key,required)
    for key in ('categories','tags'):string_list(metadata.get(key),key)
    require(all(v in NATIVE_CATEGORIES for v in metadata['categories']),'Unsupported preset category')
    for key in ('createdAt','modifiedAt'):
        require(key in metadata,'Missing '+key);date(metadata[key],key)
    require('macroNames' not in metadata,'Macro-name extension needs native support')
    collection=doc.get('collection');require(isinstance(collection,dict),'Invalid collection')
    identity(collection.get('id'),'collection ID');text(collection.get('name'),128,'collection name',True)
    if 'origin' in doc:
        origin=doc['origin'];require(isinstance(origin,dict),'Invalid origin')
        identity(origin.get('collectionId'),'source collection ID')
        for key,maximum in [('bank',15),('slot',127)]:require(type(origin.get(key)) is int and 0<=origin[key]<=maximum,'Invalid original '+key)
        text(origin.get('sourceFile'),200,'source filename',True)
        require(not any(c in origin['sourceFile'] for c in '/\\') and origin['sourceFile'] not in {'.','..'},'Invalid source filename')
    if 'unavailable' in doc:text(doc['unavailable'],300,'unavailable reason',True)
    sound=doc.get('sound');require(isinstance(sound,dict) and sound.get('encoding')=='an1x-sysex','Unsupported sound encoding')
    require(not {'fine','voiceLimits','lfoTempo'}.intersection(sound),'Sound extension needs additional native support')
    encoded=sound.get('data');require(isinstance(encoded,str) and len(encoded)<=699052,'Invalid base64 length')
    data=base64.b64decode(encoded,validate=True)
    require(len(data)<=524288 and base64.b64encode(data).decode()==encoded,'Non-canonical base64')
    require(sound.get('sha256')==hashlib.sha256(data).hexdigest(),'Sound checksum mismatch')
    canonical_identity(doc)
    require(not sanitize_preset(copy.deepcopy(doc)),'Invalid or incompatible text/tags')

def unique_object(pairs):
    result={}
    for key,value in pairs:
        require(key not in result,'Duplicate JSON key: '+key);result[key]=value
    return result

def validate_folder(root):
    checked=0
    for path in sorted(Path(root).rglob('*.vanixpreset')):
        data=path.read_bytes();require(len(data)<=1048576,'Preset exceeds 1 MiB: '+str(path))
        doc=json.loads(data.decode('utf-8'),object_pairs_hook=unique_object,parse_constant=lambda v:require(False,'Non-finite JSON number'))
        try:validate(doc)
        except (ValueError,TypeError,KeyError) as error:raise ValueError(str(path)+': '+str(error)) from error
        checked+=1
    return {'presetsAccepted':checked,'portableSchemaValidation':True,'nativeDocumentValidation':False,
            'validator':'vanix-importer portable voice schema v1','unsupportedExtensions':'rejected, never bypassed'}
