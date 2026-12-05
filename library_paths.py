"""Current organized delivery; legacy fallback is kept for historical snapshots."""
import json
from pathlib import Path
from platform_paths import default_library,data_home

STATE_FILE=Path(__file__).parent/'current_library.json'
SHARED_STATE=default_library().parent/'importer-state.json'

def read_state(library=None):
    target=Path(library) if library else default_library()
    shared=target/'importer-state.json'
    legacy_default=target.resolve()==default_library().resolve()
    path=shared if shared.exists() else (SHARED_STATE if legacy_default and SHARED_STATE.exists() else STATE_FILE if legacy_default else shared)
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}

def organized_folder():
    state=read_state()
    if state:return Path(state['organized_root'])
    return data_home()/'latest-export'
