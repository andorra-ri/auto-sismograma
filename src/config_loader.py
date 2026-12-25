from pathlib import Path
import toml

CONFIG_PATH = Path(__file__).resolve().parent / 'config.toml'
_config = None

def get_config():
    global _config
    if _config is None:
        _config = toml.load(CONFIG_PATH)
    return _config
