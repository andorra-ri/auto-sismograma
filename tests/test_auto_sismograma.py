import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image

SRC_DIR = Path(__file__).resolve().parent.parent / 'src'
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class TestConfigLoader(unittest.TestCase):
    def test_get_config_works_outside_src_directory(self):
        import config_loader

        original_cwd = os.getcwd()
        config_loader._config = None
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                os.chdir(tmpdir)
                config = config_loader.get_config()
        finally:
            os.chdir(original_cwd)
            config_loader._config = None

        self.assertIn('stations', config)
        self.assertIn('PAND', config['stations'])


class TestUtilsValidation(unittest.TestCase):
    def test_check_env_vars_exits_cleanly_when_missing(self):
        import utils

        stderr = io.StringIO()
        with (
            patch.dict(os.environ, {}, clear=True),
            redirect_stderr(stderr),
            self.assertRaises(SystemExit) as ctx,
        ):
            utils.check_env_vars()

        self.assertEqual(ctx.exception.code, 1)
        self.assertIn('Missing some environment var', stderr.getvalue())

    def test_check_env_vars_exits_cleanly_when_empty(self):
        import utils

        stderr = io.StringIO()
        with (
            patch.dict(
                os.environ, {'SUPABASE_ID': '', 'SUPABASE_TOKEN': ''}, clear=True
            ),
            redirect_stderr(stderr),
            self.assertRaises(SystemExit) as ctx,
        ):
            utils.check_env_vars()

        self.assertEqual(ctx.exception.code, 1)
        self.assertIn('Missing some environment var', stderr.getvalue())

    def test_check_toml_config_exits_cleanly_on_missing_main_key(self):
        import utils

        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as ctx:
            utils.check_toml_config({'general': {}})

        self.assertEqual(ctx.exception.code, 1)
        self.assertIn('Missing some main config key', stderr.getvalue())

    def test_check_toml_config_exits_cleanly_on_missing_station_key(self):
        import utils

        bad_config = {
            'general': {},
            'metadata': {},
            'supabase': {},
            'colors': {},
            'stations': {'PAND': {'name': 'PAND'}},
        }
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as ctx:
            utils.check_toml_config(bad_config)

        self.assertEqual(ctx.exception.code, 1)
        self.assertIn('Missing some station PAND config key', stderr.getvalue())

    def test_put_copyright_and_image_metadata(self):
        import utils

        text = utils.put_copyright('Pic de Padern (PAND).')
        self.assertIn('Pic de Padern (PAND).', text)
        self.assertIn(str(datetime.now().year), text)

        metadata = utils.get_image_metadata()
        self.assertEqual(metadata['Software'], 'auto-sismograma')
        self.assertTrue(metadata['Author'])
        self.assertTrue(metadata['Copyright'])
        self.assertEqual(metadata['Disclaimer'], metadata['Copyright'])


class TestStation(unittest.TestCase):
    def test_from_dict_does_not_mutate_input_dict(self):
        from station import Station, StationNetwork

        raw = {
            'name': 'PAND',
            'client': 'RESIF',
            'network': 'FR',
            'location': '00',
            'channel': 'HHZ',
            'amplification': 2000,
            'text_station': 'Pic de Padern (PAND).',
        }

        first = Station.from_dict(raw)
        second = Station.from_dict(raw)

        self.assertEqual(raw['network'], 'FR')
        self.assertEqual(first.network, StationNetwork.FR)
        self.assertEqual(second.network, StationNetwork.FR)


class TestMainErrorIsolation(unittest.TestCase):
    def test_main_continues_when_seismogram_init_fails(self):
        import main

        sample_config = {
            'general': {'COPYRIGHT': 'Test'},
            'metadata': {'AUTHOR': 'Author', 'COPYRIGHT': 'Copy'},
            'supabase': {'BUCKET': 'seismograms'},
            'colors': {'YESTERDAY': '#a3abbd', 'TODAY': '#802644'},
            'stations': {
                'PAND': {
                    'name': 'PAND',
                    'client': 'RESIF',
                    'network': 'FR',
                    'location': '00',
                    'channel': 'HHZ',
                    'amplification': 2000,
                    'text_station': 'PAND',
                },
                'SCOL': {
                    'name': 'SCOL',
                    'client': 'ICGC',
                    'network': 'CA',
                    'location': '',
                    'channel': 'HNZ',
                    'amplification': 8000,
                    'text_station': 'SCOL',
                },
            },
        }

        created_stations = []

        def seismogram_factory(station):
            if station.name == 'PAND':
                raise ConnectionError('RESIF FDSN unreachable')
            mock_seismogram = MagicMock()
            mock_seismogram.create.side_effect = (
                lambda **_kwargs: created_stations.append(station.name)
            )
            return mock_seismogram

        env = {'SUPABASE_ID': 'test-id', 'SUPABASE_TOKEN': 'test-token'}
        with (
            patch.dict(os.environ, env, clear=True),
            patch.object(main, 'get_config', return_value=sample_config),
            patch.object(main, 'SupabaseSaveStrategy', return_value=MagicMock()),
            patch.object(main, 'Seismogram', side_effect=seismogram_factory),
        ):
            main.main()

        self.assertEqual(created_stations, ['SCOL'])


class TestSupabaseSaveStrategy(unittest.TestCase):
    def _make_strategy(self):
        from save_strategies.supabase_save_strategy import SupabaseSaveStrategy

        mock_bucket = MagicMock()
        mock_client = MagicMock()
        mock_client.from_.return_value = mock_bucket
        with patch(
            'save_strategies.supabase_save_strategy.create_client',
            return_value=mock_client,
        ):
            strategy = SupabaseSaveStrategy('proj', 'tok', 'seismograms')
        return strategy, mock_bucket

    def test_save_uploads_png_bytes_with_metadata_and_no_temp_files(self):
        strategy, mock_bucket = self._make_strategy()
        mock_bucket.list.return_value = []

        fig, ax = plt.subplots()
        ax.plot([0, 1], [0, 1])
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                with patch.object(tempfile, 'tempdir', tmpdir):
                    strategy.save('PAND.latest.png', fig)
                leftover_files = list(Path(tmpdir).iterdir())
        finally:
            plt.close(fig)

        self.assertEqual(leftover_files, [])
        mock_bucket.upload.assert_called_once()
        name, payload, headers = mock_bucket.upload.call_args[0]
        self.assertEqual(name, 'PAND.latest.png')
        self.assertIsInstance(payload, bytes)
        self.assertEqual(headers, {'content-type': 'image/png'})

        with Image.open(io.BytesIO(payload)) as img:
            self.assertEqual(img.format, 'PNG')
            self.assertEqual(img.info.get('Software'), 'auto-sismograma')
            self.assertIn('Author', img.info)
            self.assertIn('Copyright', img.info)

    def test_save_updates_existing_file(self):
        strategy, mock_bucket = self._make_strategy()
        mock_bucket.list.return_value = [{'name': 'PAND.latest.png'}]

        fig, ax = plt.subplots()
        ax.plot([0, 1], [0, 1])
        try:
            strategy.save('PAND.latest.png', fig)
        finally:
            plt.close(fig)

        mock_bucket.update.assert_called_once()
        mock_bucket.upload.assert_not_called()
        name, payload, headers = mock_bucket.update.call_args[0]
        self.assertEqual(name, 'PAND.latest.png')
        self.assertIsInstance(payload, bytes)
        self.assertEqual(headers, {'content-type': 'image/png'})

    def test_save_leaves_no_temp_file_when_upload_fails(self):
        strategy, mock_bucket = self._make_strategy()
        mock_bucket.list.side_effect = RuntimeError('Supabase unavailable')

        fig, ax = plt.subplots()
        ax.plot([0, 1], [0, 1])
        raised = False
        try:
            with (
                tempfile.TemporaryDirectory() as tmpdir,
                patch.object(tempfile, 'tempdir', tmpdir),
            ):
                try:
                    strategy.save('PAND.latest.png', fig)
                except RuntimeError:
                    raised = True
                    leftover_files = list(Path(tmpdir).iterdir())
        finally:
            plt.close(fig)

        self.assertTrue(raised)
        self.assertEqual(leftover_files, [])


if __name__ == '__main__':
    unittest.main()
