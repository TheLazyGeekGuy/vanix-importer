"""Stable logical banks for source files carrying one voice."""
import re
import uuid
from pathlib import Path

def slug(value):
    return re.sub(r'[^a-z0-9]+','-',value.lower()).strip('-')

def single_collection(path, source_root, output_root=None):
    path=Path(path);source_root=Path(source_root)
    try:parts=list(path.relative_to(source_root).parent.parts)
    except ValueError:
        parts=[]
        if output_root:
            for name in ('archives','staging'):
                try:parts=list(path.relative_to(Path(output_root)/name).parent.parts);break
                except ValueError:pass
        if not parts:parts=[path.parent.name]
    # ZIP payloads can repeat the archive's root folder.
    parts=[v for i,v in enumerate(parts) if i==0 or slug(v)!=slug(parts[i-1])]
    # These are established collection roots, present both unpacked and in ZIPs.
    for i,part in enumerate(parts):
        if slug(part) in ('yamaha-uk-voices','teklab-an1x-mailing-list','yahoo-an1x','yahoo-an1x-mailing-list-2'):
            parts=parts[i:];break
    while parts and slug(parts[-1]).removesuffix('-folder')==slug(path.stem):parts.pop()
    if not parts:
        return {'id':str(uuid.uuid5(uuid.NAMESPACE_URL,'vanix-importer:single:uncategorized')),'name':'AN1x — Singles'}
    key='/'.join(slug(p) for p in parts)
    if slug(parts[0])=='yamaha-uk-voices':
        display='Yamaha UK — '+' / '.join(parts[1:] or ['Singles'])
    else:display=' / '.join(parts)
    return {'id':str(uuid.uuid5(uuid.NAMESPACE_URL,'vanix-importer:single:'+key)),'name':display}
