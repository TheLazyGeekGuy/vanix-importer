#!/usr/bin/env python3
"""Package the complete importer as one portable Python zip application."""
import hashlib,json,zipfile
from pathlib import Path

MODULES=['import_library.py','convert_batch.py','legacy_formats.py','vanix_importer.py',
         'collection_groups.py','preset_text.py','preset_filenames.py','vanix_categories.py',
         'dedup_identity.py','dedup_audit.py','organize_presets.py','library_paths.py',
         'activate_organized_library.py','repair_preset_text.py','verify_clean_library.py',
         'validate_native.cjs','platform_paths.py','portable_validation.py','bank_dedup.py']

def main():
    root=Path(__file__).parent;target=root/'vanix-importer.pyz'
    launcher='''import sys,tempfile,zipfile
from pathlib import Path
archive=Path(sys.argv[0]).resolve()
with tempfile.TemporaryDirectory(prefix='vanix-importer-') as temporary:
    root=Path(temporary)
    with zipfile.ZipFile(archive) as bundle:
        for name in bundle.namelist():
            if name!='__main__.py' and Path(name).name==name:(root/name).write_bytes(bundle.read(name))
    sys.path.insert(0,str(root))
    from import_library import cli
    cli()
'''
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('__main__.py',launcher)
        for name in MODULES:archive.write(root/name,name)
        if (root/'LICENSE').exists():archive.write(root/'LICENSE','LICENSE')
    dist=root/'dist';dist.mkdir(exist_ok=True)
    portable=dist/target.name;portable.write_bytes(target.read_bytes())
    distribution=dist/'vanix-importer-portable.zip'
    with zipfile.ZipFile(distribution,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(target,target.name)
        for name in MODULES:archive.write(root/name,'src/'+name)
        for name in ('LICENSE','README.md'):
            if (root/name).exists():archive.write(root/name,name)
        for folder in ('docs','examples'):
            for path in sorted((root/folder).glob('*')):
                if path.is_file():archive.write(path,path.relative_to(root))
        for path in sorted((root/'distribution').iterdir()):
            info=zipfile.ZipInfo.from_file(path,path.name)
            if path.suffix in {'.sh','.command'}:info.external_attr=0o100755<<16
            info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,path.read_bytes())
    report={'artifact':str(portable),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'modules':MODULES,
            'distribution':str(distribution),'distribution_sha256':hashlib.sha256(distribution.read_bytes()).hexdigest(),
            'requirements':['Python 3.10+'],'optional':['Node.js and your installed VANIX JavaScript bundle for native validation']}
    (root/'bundle-manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':main()
