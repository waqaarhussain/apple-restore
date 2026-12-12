import hashlib
import io
import json
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import device_workflow as workflow
from restore_runner import inspect_ipsw


class FirmwareTests(unittest.TestCase):
    def test_newest_signed_stable_model_release(self):
        entries = [
            {'signed': True, 'version': '13.4.8', 'releasedate': '2026-12-01', 'buildid': 'old'},
            {'signed': True, 'version': '26.6.1', 'releasedate': '2026-10-01', 'buildid': 'current'},
            {'signed': False, 'version': '27.0', 'buildid': 'unsigned'},
            {'signed': True, 'version': '27.1 beta', 'buildid': 'beta'},
        ]
        self.assertEqual(workflow.latest_signed({'firmwares': entries})['buildid'], 'current')
        with self.assertRaises(workflow.WorkflowError):
            workflow.latest_signed({'firmwares': entries[2:]})

    def test_supported_families(self):
        for product in ['iPhone15,2', 'iPad13,1', 'iPod9,1', 'AppleTV5,3']:
            self.assertTrue(workflow.supported_product(product))
        for product in ['Watch7,1', 'AppleTV6,2', 'Mac14,2', 'AudioAccessory5,1', 'iPhone']:
            self.assertFalse(workflow.supported_product(product))

    def test_apple_download_origin(self):
        self.assertTrue(workflow.apple_url('https://updates.cdn-apple.com/a.ipsw'))
        self.assertTrue(workflow.apple_url('https://appldnld.apple.com/a.ipsw'))
        self.assertFalse(workflow.apple_url('https://apple.com.example.org/a.ipsw'))
        self.assertFalse(workflow.apple_url('http://appldnld.apple.com/a.ipsw'))

    def test_firmware_model_and_build_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'device.ipsw'
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('BuildManifest.plist', plistlib.dumps({
                    'SupportedProductTypes': ['iPhone15,2'], 'ProductVersion': '26.6.1',
                    'ProductBuildVersion': 'TEST',
                }))
            digest = workflow.file_digest(path, 'sha256')
            state = {'product': 'iPhone15,2'}
            firmware = {'version': '26.6.1', 'buildid': 'TEST'}
            workflow.verify_firmware(path, state, firmware, 'sha256', digest)
            with self.assertRaises(ValueError):
                inspect_ipsw(path, 'iPad13,1')
            with self.assertRaises(workflow.WorkflowError):
                workflow.verify_firmware(path, state, {'version': '26.6', 'buildid': 'OTHER'}, 'sha256', digest)
            with self.assertRaises(workflow.WorkflowError):
                workflow.verify_firmware(path, state, firmware, 'sha256', '0' * 64)

    def test_download_cache_is_verified_and_state_is_preserved(self):
        contents = io.BytesIO()
        with zipfile.ZipFile(contents, 'w') as archive:
            archive.writestr('BuildManifest.plist', plistlib.dumps({
                'SupportedProductTypes': ['iPad13,1'], 'ProductVersion': '26.6.1',
                'ProductBuildVersion': 'TEST',
            }))
        payload = contents.getvalue()
        firmware = {'signed': True, 'version': '26.6.1', 'buildid': 'TEST',
                    'url': 'https://updates.cdn-apple.com/iPad.ipsw',
                    'sha256sum': hashlib.sha256(payload).hexdigest(), 'filesize': len(payload)}
        class Response:
            url = firmware['url']
            headers = {'Content-Length': str(len(payload))}
            def raise_for_status(self): pass
            def json(self): return {'identifier': 'iPad13,1', 'firmwares': [firmware]}
            def iter_content(self, size): yield payload
            def __enter__(self): return self
            def __exit__(self, *args): pass
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            state = {'product': 'iPad13,1', 'ecid': '0x123'}
            with patch.object(workflow.requests, 'get', return_value=Response()) as get:
                path, _ = workflow.download_latest(state, folder)
                self.assertEqual(path.read_bytes(), payload)
                self.assertEqual(get.call_count, 2)
                get.reset_mock()
                workflow.download_latest(state, folder)
                self.assertEqual(get.call_count, 1)
                path.write_bytes(b'corrupt')
                workflow.download_latest(state, folder)
                self.assertEqual(path.read_bytes(), payload)
            workflow.save_state(folder / 'state.json', state)
            self.assertEqual(json.loads((folder / 'state.json').read_text()), state)
            self.assertFalse((folder / 'iPad.ipsw.part').exists())

    def test_signing_recheck_rejects_withdrawn_build(self):
        class Response:
            def raise_for_status(self): pass
            def json(self): return {'firmwares': [{'buildid': 'TEST', 'signed': False}]}
        with patch.object(workflow.requests, 'get', return_value=Response()):
            with self.assertRaises(workflow.WorkflowError):
                workflow.recheck_signed({'product': 'iPhone15,2', 'build': 'TEST'})

class DetectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_normal_usb_identity_and_swap_rejection(self):
        import types
        from unittest.mock import AsyncMock
        client = types.SimpleNamespace(product_type='iPhone15,2', ecid=123,
                                       get_value=AsyncMock(return_value=True), close=AsyncMock())
        mux = types.ModuleType('pymobiledevice3.usbmux')
        mux.list_devices = AsyncMock(return_value=[types.SimpleNamespace(connection_type='USB', serial='test-device')])
        package = types.ModuleType('pymobiledevice3')
        package.usbmux = mux
        lockdown = types.ModuleType('pymobiledevice3.lockdown')
        lockdown.create_using_usbmux = AsyncMock(return_value=client)
        irecv = types.ModuleType('pymobiledevice3.irecv')
        irecv.IRecv = object
        modules = {'pymobiledevice3': package, 'pymobiledevice3.usbmux': mux,
                   'pymobiledevice3.lockdown': lockdown, 'pymobiledevice3.irecv': irecv}
        with patch.dict(sys.modules, modules), patch.object(workflow, 'recovery_inventory', return_value=[]):
            state = await workflow.detect()
            self.assertEqual(state['product'], 'iPhone15,2')
            self.assertEqual(int(state['ecid'], 0), 123)
            with self.assertRaises(workflow.WorkflowError) as error:
                await workflow.detect({'ecid': '0x456', 'product': 'iPhone15,2'})
            self.assertEqual(error.exception.code, 22)
            mux.list_devices.return_value *= 2
            with self.assertRaises(workflow.WorkflowError) as error:
                await workflow.detect()
            self.assertEqual(error.exception.code, 22)


class ReminderTests(unittest.TestCase):
    def test_reminder_only_before_restore_ramdisk_and_filesystem(self):
        import contextlib
        import queue
        from unittest.mock import MagicMock
        import restore_runner as runner
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.ipsw'
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('BuildManifest.plist', plistlib.dumps({
                    'SupportedProductTypes': ['iPhone15,2'], 'ProductVersion': '26.6.1',
                    'ProductBuildVersion': 'TEST'}))
            for stage in ['', 'INFO Sending RestoreRamDisk\n', 'INFO sending filesystem now\n']:
                events = ([stage] if stage else []) + ['waiting for device to reconnect...\n', queue.Empty(), None]
                def get(timeout):
                    event = events.pop(0)
                    if isinstance(event, Exception): raise event
                    return event
                messages = MagicMock()
                messages.get.side_effect = get
                process = MagicMock()
                process.wait.return_value = 0
                output = io.StringIO()
                with patch.object(runner.subprocess, 'Popen', return_value=process), \
                     patch.object(runner.queue, 'Queue', return_value=messages), \
                     patch.object(runner.threading, 'Thread'), \
                     patch.object(runner.time, 'monotonic', side_effect=[1, 50]), \
                     contextlib.redirect_stdout(output):
                    runner.run_restore(path, '0x123', Path(directory), 'iPhone15,2')
                self.assertEqual('EARLY USB RECONNECT WAIT' in output.getvalue(), stage == '')


if __name__ == '__main__':
    unittest.main()
