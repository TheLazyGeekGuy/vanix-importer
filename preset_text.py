"""Printable text for VANIX metadata; never alter encoded synthesis data."""
import re,hashlib,unicodedata

BAD_SINGLE=re.compile(r'[\x00-\x1f\x7f-\x9f]')
BAD_MULTI=re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]')

def clean_text(text,multiline=False):
    text=''.join(c for c in text if unicodedata.category(c)!='Cf')
    return (BAD_MULTI if multiline else BAD_SINGLE).sub(' ',text).strip()

def compact_tag(tag):
    text=clean_text(tag)
    if len(text.encode('utf-8'))<=32:return text
    prefix=text.encode('utf-8')[:23].decode('utf-8','ignore').rstrip()
    return prefix+'~'+hashlib.sha256(text.encode()).hexdigest()[:8]

def clean_fields(value,key=''):
    if isinstance(value,str):
        rx=BAD_MULTI if key=='comments' else BAD_SINGLE
        return clean_text(value,key=='comments') if rx.search(value) or any(unicodedata.category(c)=='Cf' for c in value) else value
    if isinstance(value,list):return [clean_fields(v,key) for v in value]
    if isinstance(value,dict):return {k:clean_fields(v,k) for k,v in value.items()}
    return value

def sanitize_preset(document):
    changes=[]
    for field in ('metadata','origin','collection'):
        if field not in document:continue
        def scan(value,path,key=''):
            if isinstance(value,str):
                # Ordinary leading/trailing whitespace is not itself invalid.
                rx=BAD_MULTI if key=='comments' else BAD_SINGLE
                return [(path,value,clean_text(value,key=='comments'))] if rx.search(value) or any(unicodedata.category(c)=='Cf' for c in value) else []
            if isinstance(value,list):return [c for i,v in enumerate(value) for c in scan(v,f'{path}[{i}]',key)]
            if isinstance(value,dict):return [c for k,v in value.items() for c in scan(v,path+'.'+k,k)]
            return []
        found=scan(document[field],field)
        if found:
            document[field]=clean_fields(document[field]);changes.extend(found)
    metadata=document.get('metadata',{})
    tags=metadata.get('tags',[])
    if isinstance(tags,list):
        normalized=[]
        for i,tag in enumerate(tags):
            if not isinstance(tag,str):normalized.append(tag);continue
            compact=compact_tag(tag)
            if compact!=tag:changes.append((f'metadata.tags[{i}]',tag,compact))
            if compact not in normalized:normalized.append(compact)
        if len(normalized)>32:
            ordered=sorted(normalized,key=lambda t:(isinstance(t,str) and t.startswith(('bank:','source:')),str(t)))
            limited=ordered[:32]
            changes.append(('metadata.tags',normalized,limited));normalized=limited
        metadata['tags']=normalized
    return changes
