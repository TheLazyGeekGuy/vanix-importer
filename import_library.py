#!/usr/bin/env python3
"""Import supported libraries into VANIX in one command, keeping original banks.

Requires Python 3.10+ only. Node.js and a vendor bundle enable optional native validation.
No third-party Python packages. Close VANIX before installation; --prepare-only
can run while it is open, followed by --resume RUN_DIRECTORY after quitting.
"""
import argparse,contextlib,copy,json,os,shutil,subprocess,sys,uuid
from datetime import datetime
from pathlib import Path
from convert_batch import main as convert
from dedup_identity import canonical_identity
from dedup_audit import audit
from organize_presets import build,verify,catalogue_rows
from preset_filenames import preset_filename
from library_paths import read_state
from vanix_importer import DEFAULT_VANIX
from activate_organized_library import main as activate
from verify_clean_library import verify_library
from vanix_categories import NATIVE_CATEGORIES
from platform_paths import discover_library,data_home,native_bundle
from portable_validation import validate_folder

def write_json(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def original_bank_map(library):
    """Recover original banks from the catalogue of an earlier category layout."""
    state=read_state(library)
    if not state:return {}
    catalogue=Path(state['organized_root'])/'catalogue.jsonl'
    if not catalogue.exists():return {}
    result={}
    for row in catalogue_rows(catalogue):
        for source in row['sources']:
            if source.get('collection'):result[source['id']]=source['collection']
    return result

def historical_sources(library):
    """Recover bank memberships lost by the earlier global category layout."""
    state=read_state(library)
    if not state:return []
    if state.get('bank_mode')=='original':return []
    organized=Path(state['organized_root'])
    manifest=json.loads((organized/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('bank_mode')=='original':return []
    paths={}
    for row in catalogue_rows(organized/'catalogue.jsonl'):
        for source in row['sources']:paths[source['path']]=source['file_sha256']
    return sorted(paths.items())

def prepare(sources,run,library,validation='auto',validator_bundle=None,node=None):
    progress=sys.stdout
    if run.is_relative_to(library) or library.is_relative_to(run):raise ValueError('Run directory and target library must be separate trees')
    for source in sources:
        if not source.exists():raise ValueError('Source does not exist: '+str(source))
        if run.is_relative_to(source) or source.is_relative_to(run):
            raise ValueError('Source and output must be separate trees')
        if source.is_relative_to(library) or library.is_relative_to(source):raise ValueError('Source and target library must be separate trees')
    run.mkdir(parents=True,exist_ok=False)
    print('Snapshotting existing presets and recovering original bank memberships...',file=progress,flush=True)
    merged=run/'input';merged.mkdir();documents={};reports=[]
    banks=original_bank_map(library)
    # Snapshot all current presets, including sounds unrelated to this import.
    active=library/'Presets'
    category_banks={str(uuid.uuid5(uuid.NAMESPACE_URL,'vanix-organized-native:'+c)) for c in [*NATIVE_CATEGORIES,'unclassified']}
    for path in sorted(active.glob('*.vanixpreset')):
        doc=json.loads(path.read_bytes());canonical_identity(doc)
        if doc['collection']['id'] in category_banks:
            doc['collection']=copy.deepcopy(banks.get(doc['id'],doc['collection']))
        if doc['id'] in documents:raise ValueError('Duplicate active preset ID')
        documents[doc['id']]=doc
    active_ids=set(documents);recovered=historical_sources(library)
    from convert_batch import digest
    for filename,expected in recovered:
        data=Path(filename).read_bytes()
        if digest(data)!=expected:raise ValueError('Historical source changed: '+filename)
        doc=json.loads(data);canonical_identity(doc)
        if doc['id'] not in documents:documents[doc['id']]=doc
    write_json(run/'historical-recovery.json',{'sources':[{'path':p,'sha256':h} for p,h in recovered]})
    with (run/'conversion.log').open('w',encoding='utf-8') as log,contextlib.redirect_stdout(log):
        for n,source in enumerate(sources):
            print(f'Converting source {n+1}/{len(sources)}: {source}',file=progress,flush=True)
            converted=run/f'converted-{n+1}'
            reports.append(convert(['--source',str(source),'--output',str(converted)]))
            for path in sorted((converted/'Presets').glob('*.vanixpreset')):
                incoming=json.loads(path.read_bytes());identity=incoming['id']
                if identity in documents:
                    if canonical_identity(documents[identity])[0]!=canonical_identity(incoming)[0]:
                        raise ValueError('Same preset ID has a different sound; active preset preserved: '+identity)
                    continue
                documents[identity]=incoming
    if not documents:raise ValueError('No supported presets found; nothing installed')
    for identity,doc in documents.items():
        write_json(merged/preset_filename(doc['metadata']['name'],identity),doc)
    organized=run/'library'
    print(f'Building original banks from {len(documents)} source presets...',file=progress,flush=True)
    with (run/'validation.log').open('w',encoding='utf-8') as log,contextlib.redirect_stdout(log):
        build(merged,organized,active if active.exists() else None,bank_mode='original')
        manifest=json.loads((organized/'manifest.json').read_text(encoding='utf-8'))
        if manifest['invalid_presets_preserved']:raise ValueError('Invalid native presets; installation refused')
        print('Checking source hashes and comparing every bank member independently...',file=progress,flush=True)
        verify(organized);independent=audit(organized)
    print('Validating all exports with the portable voice schema...',file=progress,flush=True)
    native=validate_folder(organized)
    bundle=native_bundle(validator_bundle) if validation!='portable' else None
    node=node or os.environ.get('VANIX_NODE') or shutil.which('node')
    if validation=='native' and not (node and bundle):raise ValueError('Native validation requires Node.js and --validator-bundle FILE (or VANIX_VALIDATOR_BUNDLE)')
    if validation!='portable' and node and bundle:
        print('Also validating with the installed native VANIX schema...',file=progress,flush=True)
        result=subprocess.run([str(node),str(Path(__file__).with_name('validate_native.cjs')),str(organized),str(bundle)],capture_output=True,text=True,check=True)
        native.update(json.loads(result.stdout))
    if native['presetsAccepted']!=manifest['unique_presets']:raise ValueError('Native validation count differs')
    write_json(organized/'validation-gates.json',native)
    report={'run_directory':str(run),'organized_library':str(organized),'target_library':str(library),'source_roots':[str(p) for p in sources],
            'previous_active_presets':len(active_ids),'presets':manifest['unique_presets'],
            'banks':len(manifest['banks']),'deduplication_scope':'original-bank',
            'source_presets':manifest['input_presets'],'copies_consolidated':manifest['duplicate_copies_consolidated'],
            'historical_sources_recovered':len(recovered),
            'conversion_reports':[str(run/f'converted-{n+1}'/'report.json') for n in range(len(reports))],
            'unconverted_files':sum(r['unconverted_files'] for r in reports),
            'independent_audit':independent,'native_validation':native,'installed':False}
    write_json(run/'import-report.json',report)
    return report

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,action='append',help='Source folder or file; repeat for multiple sources')
    parser.add_argument('--output',type=Path,help='Fresh run directory (all reports, backups and exports are retained)')
    parser.add_argument('--library',type=Path,help='Target VANIX User Library; auto-detect an existing library if omitted')
    parser.add_argument('--config',type=Path,help='JSON configuration; relative paths resolve beside this file')
    parser.add_argument('--validation',choices=['auto','portable','native'],help='Always use portable checks; auto adds native validation when available')
    parser.add_argument('--validator-bundle',type=Path,help='VANIX JavaScript bundle from your own installation (optional)')
    parser.add_argument('--node',help='Node.js executable for optional native validation')
    parser.add_argument('--process-check',choices=['required','off'],default='required',help='Use off only for an offline destination unused by VANIX or any host')
    parser.add_argument('--prepare-only',action='store_true',help='Prepare and validate without installing')
    parser.add_argument('--resume',type=Path,help='Install an already prepared run after quitting VANIX')
    args=parser.parse_args(argv)
    if args.resume and (args.source or args.output or args.config):parser.error('--resume cannot be combined with --source, --output or --config')
    config={};base=Path.cwd()
    if args.config:
        config_path=args.config.expanduser().resolve();base=config_path.parent
        config=json.loads(config_path.read_text(encoding='utf-8'))
        if not isinstance(config,dict) or set(config)-{'sources','library','output','validation','validator_bundle','node'}:parser.error('Invalid configuration keys')
        if not isinstance(config.get('sources',[]),list) or not all(isinstance(p,str) for p in config.get('sources',[])):parser.error('Configuration sources must be an array of paths')
        if any(not isinstance(v,str) for k,v in config.items() if k!='sources'):parser.error('Configuration path/options must be strings')
    def configured_path(value):
        p=Path(os.path.expandvars(value)).expanduser();return (base/p).resolve() if not p.is_absolute() else p.resolve()
    sources=[p.expanduser().resolve() for p in args.source] if args.source else [configured_path(p) for p in config.get('sources',[])]
    validation=args.validation or config.get('validation','auto')
    if validation not in {'auto','portable','native'}:parser.error('Invalid validation mode')
    bundle=args.validator_bundle or (configured_path(config['validator_bundle']) if config.get('validator_bundle') else None)
    node=args.node or config.get('node')
    if node and args.node is None and ('/' in node or '\\' in node):node=str(configured_path(node))
    if args.resume:
        run=args.resume.expanduser().resolve();report=json.loads((run/'import-report.json').read_text(encoding='utf-8'))
        saved=report.get('target_library') or report.get('activation',{}).get('active_library')
        library=args.library.expanduser().resolve() if args.library else Path(saved).resolve() if saved else discover_library()
        if saved and library!=Path(saved).resolve():parser.error('Prepared import belongs to another library; prepare again for this destination')
        if report['installed']:
            verify_library(library,run/'library');print('Already installed; verification passed.');return report
    else:
        if not sources:parser.error('Provide --source PATH (repeatable) or --config FILE; no personal source paths are built in')
        if args.library:library=args.library.expanduser().resolve()
        elif config.get('library'):library=configured_path(config['library'])
        elif args.prepare_only:library=data_home()/'offline-empty-library'
        else:library=discover_library()
        run=(args.output.expanduser().resolve() if args.output else configured_path(config['output']) if config.get('output') else data_home()/'runs'/datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
        print('Preparing import; original banks and existing presets will be preserved.',flush=True)
        report=prepare(sources,run,library,validation,bundle,node)
    if not args.prepare_only:
        report['activation']=activate(['--source',str(run/'library'),'--library',str(library),'--process-check',args.process_check])
        report['verification']=verify_library(library,run/'library');report['installed']=True
        write_json(run/'import-report.json',report)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if args.prepare_only:print('Prepared. To install after closing VANIX: python3 import_library.py --resume '+str(run))
    return report

def cli():
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(errors='backslashreplace')
    try:main()
    except (ValueError,RuntimeError,OSError,subprocess.CalledProcessError) as error:
        print('Import stopped: '+str(error),file=sys.stderr)
        if isinstance(error,subprocess.CalledProcessError) and error.stderr:print(error.stderr,file=sys.stderr)
        sys.exit(1)

if __name__=='__main__':cli()
