#!/usr/bin/env python3
"""Host-only exact native-entry checks; no Android device or network required."""
import ast
import importlib.util
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET


SOURCE = Path(__file__).with_name('browser-controls-smoke.py')
SPEC = importlib.util.spec_from_file_location('browser_controls_smoke', SOURCE)
DRIVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DRIVER)
TREE = ast.parse(SOURCE.read_text(encoding='utf-8'))
MAIN = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
ENTRY = next(n for n in MAIN.body if isinstance(n, ast.FunctionDef) and n.name == 'edit_field')


class NativeEntryTests(unittest.TestCase):
    def setUp(self):
        self.sentinel = patch.object(subprocess, 'run', side_effect=AssertionError('Device access forbidden'))
        self.blocked = self.sentinel.start()
        self.old_time = DRIVER.time

    def tearDown(self):
        DRIVER.time = self.old_time
        self.assertEqual(self.blocked.call_count, 0)
        self.sentinel.stop()

    def fixture(self, *, delayed=0, dropped_at=None, wrong_at=None,
                focus_change_at=None, owner_change_at=None, read_seconds=.2,
                late_at=None, initial=''):
        clock = [0.0]
        state = {'text': initial, 'pending': None, 'remaining': 0, 'sent': []}
        result = {'substage': 'shortcut form: type and read back name'}

        def sleep(seconds):
            clock[0] += seconds

        fake_time = SimpleNamespace(monotonic=lambda: clock[0], sleep=sleep)
        DRIVER.time = fake_time

        def ui():
            pending = state['pending'] is not None
            ordinal = len(state['sent'])
            clock[0] += 5 if pending and ordinal == late_at else read_seconds
            if pending and ordinal != dropped_at:
                if state['remaining']:
                    state['remaining'] -= 1
                else:
                    state['text'] += 'Z' if ordinal == wrong_at else state['pending']
                    state['pending'] = None
            title = ET.Element('node', {'resource-id': 'android:id/alertTitle',
                               'text': 'unexpected owner' if pending and ordinal == owner_change_at
                               else '\u7f16\u8f91\u5feb\u6377\u5165\u53e3'})
            changed = pending and ordinal == focus_change_at
            name = ET.Element('node', {'class': 'android.widget.EditText',
                              'package': 'com.lantern.tvbrowser', 'text': state['text'],
                              'focused': 'false' if changed else 'true'})
            url = ET.Element('node', {'class': 'android.widget.EditText',
                             'package': 'com.lantern.tvbrowser', 'text': '',
                             'focused': 'true' if changed else 'false'})
            return [title, name, url]

        def key(code):
            if code == 67:
                state['text'] = state['text'][:-1]
            elif code != 123:
                raise AssertionError('Unexpected fake key')

        def adb(*parts):
            self.assertEqual(parts[:3], ('shell', 'input', 'text'))
            self.assertIsNone(state['pending'], 'Text was resent before exact readback')
            self.assertEqual(len(parts[3]), 1)
            state['sent'].append(parts[3])
            state['pending'] = parts[3]
            state['remaining'] = delayed

        namespace = dict(DRIVER.__dict__)
        namespace.update({'result': result, 'time': fake_time, 'ui': ui,
                          'wait_window': lambda: None, 'key': key, 'adb': adb})
        exec(compile(ast.Module(body=[ENTRY], type_ignores=[]), str(SOURCE), 'exec'), namespace)
        return namespace['edit_field'], result, state, clock

    def test_immediate_input_exact_and_sent_once(self):
        enter, result, state, _ = self.fixture()
        enter('qa-A')
        self.assertEqual(state['sent'], list('qa-A'))
        record = result['paced_native_entry_observations'][0]
        self.assertTrue(record['exact_final'])
        self.assertTrue(all(x['exact'] and x['reads'] == 1 for x in record['readback_waits']))

    def test_delayed_prefix_and_final_wait_without_resend(self):
        enter, result, state, _ = self.fixture(delayed=2)
        enter('qa-A')
        self.assertEqual(state['sent'], list('qa-A'))
        waits = result['paced_native_entry_observations'][0]['readback_waits']
        self.assertTrue(all(x['reads'] == 3 and x['previous_value_reads'] == 2 for x in waits[1:]))
        self.assertTrue(waits[-1]['final'] and waits[-1]['exact'])

    def test_existing_name_clears_then_delayed_replacement_is_exact(self):
        enter, result, state, _ = self.fixture(delayed=1, initial='qa-old')
        enter('qa-new')
        self.assertEqual(state['sent'], list('qa-new'))
        self.assertEqual(state['text'], 'qa-new')
        self.assertEqual(result['paced_native_entry_observations'][0]['initial_length'], 6)

    def test_dropped_prefix_times_out_and_sends_no_next_character(self):
        enter, result, state, _ = self.fixture(dropped_at=1)
        with self.assertRaisesRegex(AssertionError, 'within five seconds'):
            enter('qa-A')
        self.assertEqual(state['sent'], ['q'])
        self.assertTrue(result['paced_native_entry_observations'][0]['readback_waits'][-1]['deadline_exceeded'])

    def test_dropped_final_character_times_out_without_resend(self):
        enter, result, state, _ = self.fixture(dropped_at=2)
        with self.assertRaisesRegex(AssertionError, 'within five seconds'):
            enter('qa')
        self.assertEqual(state['sent'], ['q', 'a'])
        self.assertFalse(result['paced_native_entry_observations'][0]['exact_final'])

    def test_wrong_character_fails_immediately_without_next_send(self):
        enter, result, state, _ = self.fixture(wrong_at=1)
        with self.assertRaisesRegex(AssertionError, 'unexpected value'):
            enter('qa-A')
        self.assertEqual(state['sent'], ['q'])
        sample = result['paced_native_entry_observations'][0]['readback_waits'][-1]
        self.assertEqual(sample['reads'], 1)
        self.assertTrue(sample['unexpected_value'])

    def test_focus_change_fails_before_further_input(self):
        enter, result, state, _ = self.fixture(focus_change_at=1)
        with self.assertRaisesRegex(AssertionError, 'focus changed'):
            enter('qa-A')
        self.assertEqual(state['sent'], ['q'])
        self.assertTrue(result['paced_native_entry_observations'][0]['readback_waits'][-1]['guard_failed'])

    def test_owner_change_fails_before_further_input(self):
        enter, _, state, _ = self.fixture(owner_change_at=1)
        with self.assertRaisesRegex(AssertionError, 'title changed'):
            enter('qa-A')
        self.assertEqual(state['sent'], ['q'])

    def test_exact_but_late_prefix_cannot_pass(self):
        enter, result, state, _ = self.fixture(late_at=1)
        with self.assertRaisesRegex(AssertionError, 'within five seconds'):
            enter('qa-A')
        self.assertEqual(state['sent'], ['q'])
        sample = result['paced_native_entry_observations'][0]['readback_waits'][-1]
        self.assertTrue(sample['deadline_exceeded'])
        self.assertFalse(sample['exact'])

    def test_exact_but_late_final_cannot_pass(self):
        enter, result, state, _ = self.fixture(late_at=2)
        with self.assertRaisesRegex(AssertionError, 'within five seconds'):
            enter('qa')
        self.assertEqual(state['sent'], ['q', 'a'])
        self.assertFalse(result['paced_native_entry_observations'][0]['exact_final'])

    def test_observations_contain_only_lengths_counts_flags_and_time(self):
        enter, result, _, _ = self.fixture(delayed=1)
        enter('qa-A')
        record = result['paced_native_entry_observations'][0]
        for sample in record['readback_waits']:
            self.assertTrue(all(value is None or type(value) in (bool, int, float)
                                for value in sample.values()))

    def test_older_than_immediately_previous_value_fails_without_waiting(self):
        observation = {}
        clock = [0.0]
        with self.assertRaisesRegex(AssertionError, 'unexpected value'):
            DRIVER.await_exact_native_text(lambda: '', 'q', 'qa', observation,
                                          now=lambda: clock[0], sleep=lambda _: self.fail('Unexpected wait'))
        self.assertEqual(observation['reads'], 1)
        self.assertTrue(observation['unexpected_value'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
