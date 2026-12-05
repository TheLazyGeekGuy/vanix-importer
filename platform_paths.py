"""Portable user directories and conservative discovery of existing VANIX data."""
import csv,io,os,subprocess,sys
from pathlib import Path

def data_home(system=None,environ=None,home=None):
    system=system or sys.platform;env=os.environ if environ is None else environ;home=Path(home or Path.home())
    if env.get('VANIX_IMPORTER_HOME'):return Path(env['VANIX_IMPORTER_HOME']).expanduser()
    if system=='darwin':return home/'Library/Application Support/vanix-importer'
    if system=='win32':return Path(env.get('LOCALAPPDATA',home/'AppData/Local'))/'vanix-importer'
    return Path(env.get('XDG_DATA_HOME',home/'.local/share'))/'vanix-importer'

def library_candidates(system=None,environ=None,home=None):
    system=system or sys.platform;env=os.environ if environ is None else environ;home=Path(home or Path.home())
    if env.get('VANIX_LIBRARY'):return [Path(env['VANIX_LIBRARY']).expanduser()]
    if system=='darwin':roots=[home/'Library/Application Support']
    elif system=='win32':roots=[Path(env.get('APPDATA',home/'AppData/Roaming')),Path(env.get('LOCALAPPDATA',home/'AppData/Local'))]
    else:roots=[Path(env.get('XDG_DATA_HOME',home/'.local/share')),Path(env.get('XDG_CONFIG_HOME',home/'.config'))]
    return [root/vendor/'VANIX/User Library' for root in roots for vendor in ('Isla Electronis','Isla Electronics')]+[root/'VANIX/User Library' for root in roots]

def discover_library():
    if os.environ.get('VANIX_LIBRARY'):return Path(os.environ['VANIX_LIBRARY']).expanduser().resolve()
    matches={p.resolve() for p in library_candidates() if (p/'Presets').is_dir()}
    if len(matches)==1:return matches.pop()
    raise ValueError('Specify --library PATH: '+('multiple existing VANIX libraries found' if matches else 'no existing VANIX library found')+'. Use --prepare-only to export without installing.')

def default_library():return library_candidates()[0]

def native_bundle(explicit=None):
    explicit=explicit or os.environ.get('VANIX_VALIDATOR_BUNDLE')
    if explicit:
        path=Path(explicit).expanduser().resolve()
        if not path.is_file():raise ValueError('Native validator bundle does not exist: '+str(path))
        return path
    # This layout is verified on macOS. Other layouts require the explicit bundle.
    if sys.platform=='darwin':
        for base in (Path('/Applications'),Path.home()/'Applications'):
            found=sorted((base/'VANIX.app/Contents/Resources/ui/assets').glob('vanix-*.js'))
            if len(found)==1:return found[0]
    return None

def vanix_running(system=None):
    system=system or sys.platform
    command=['tasklist','/FO','CSV','/NH'] if system=='win32' else ['ps','-A','-o','comm=']
    try:result=subprocess.run(command,capture_output=True,text=True,check=True)
    except (OSError,subprocess.SubprocessError) as error:raise RuntimeError('Cannot check running applications; close VANIX and use --prepare-only until process inspection works') from error
    names=[row[0] for row in csv.reader(io.StringIO(result.stdout)) if row] if system=='win32' else result.stdout.splitlines()
    return any(name.strip().replace('\\','/').rsplit('/',1)[-1].casefold() in {'vanix','vanix.exe'} for name in names)
