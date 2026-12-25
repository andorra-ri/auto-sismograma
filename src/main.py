#!/usr/bin/python3

import os
from datetime import datetime, timedelta
from dotenv import load_dotenv # pylint: disable=import-error

from station import Station
from seismogram import Seismogram
from save_strategies import SupabaseSaveStrategy
from save_strategies import FileSaveStrategy

from config_loader import get_config

from utils import check_toml_config, check_env_vars

load_dotenv()

def main():
    check_env_vars()

    config = get_config()
    check_toml_config(config)

    now = datetime.now()
    yesterday = now - timedelta(days=1)

    colors = (config['colors']['YESTERDAY'], config['colors']['TODAY'])

    to_supabase = SupabaseSaveStrategy(
        supabase_id=os.environ['SUPABASE_ID'],
        token=os.environ['SUPABASE_TOKEN'],
        bucket=config['supabase']['BUCKET'],
    )

    '''FOR DEBUGGING IN LOCAL ENV'''
    #to_local_file = FileSaveStrategy(path='/tmp/')

    for options in config['stations'].values():
        station = Station.from_dict(options)

        try:
            seismogram = Seismogram(station)
            seismogram.create(start_time=yesterday, end_time=now, colors=colors)

            filename = f'{station.name}.latest.png'
            seismogram.save(filename, to_supabase)
            print(f"Created seismogram for {station.name}\n\n")

        except Exception as e:
            print(f"Error creating seismograms for {station.name}")
            print(e)

    print(f"Execution completed at {now.strftime('%d/%m/%Y %H:%M')}")


if __name__ == '__main__':
    main()
