import os
import sys
from datetime import datetime
from config_loader import get_config

def check_env_vars():
    required_keys = ['SUPABASE_ID', 'SUPABASE_TOKEN']

    if not all(os.environ.get(k) for k in required_keys):
        print("Missing some environment var", file=sys.stderr)
        sys.exit(1)


def check_toml_config(config):
    required_keys = ['general', 'metadata', 'supabase', 'colors', 'stations']

    station_required_keys = [
        'name', 'client', 'network', 'location',
        'channel', 'amplification', 'text_station'
    ]

    if not all(k in config for k in required_keys):
        print("Missing some main config key", file=sys.stderr)
        sys.exit(1)

    for station, station_config in config['stations'].items():
        if not all(k in station_config for k in station_required_keys):
            print(f"Missing some station {station} config key", file=sys.stderr)
            sys.exit(1)


def put_copyright(station_text):
    config = get_config()
    general_copyright = config['general']['COPYRIGHT']
    copyright_year = str(datetime.now().year)

    copyright_text = f"{general_copyright} {copyright_year}"

    return f"{station_text} {copyright_text}"


def get_image_metadata():
    config = get_config()
    return {
        'Author': config['metadata']['AUTHOR'],
        'Copyright': config['metadata']['COPYRIGHT'],
        'Software': 'auto-sismograma',
        'Disclaimer': config['metadata']['COPYRIGHT']
    }
