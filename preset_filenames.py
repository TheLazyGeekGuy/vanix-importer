"""Portable, ASCII-only, collision-safe preset filenames."""
import re,unicodedata,uuid

def filename_slug(text):
    text=str(text).casefold().translate(str.maketrans({'œ':'oe','æ':'ae','ø':'o','ł':'l','đ':'d'}))
    text=unicodedata.normalize('NFKD',text)
    text=''.join(c for c in text if unicodedata.category(c)[0]!='C')
    text=text.encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+','-',text).strip('-')[:48].rstrip('-') or 'preset'

def preset_filename(name,preset_id):
    identity=str(uuid.UUID(str(preset_id)))
    return filename_slug(name)+'--'+identity+'.vanixpreset'
