"""Pure validation and build status regression tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from panel_extras import BuildStatus, validate_draft


class PanelExtras(unittest.TestCase):
    def test_strict_draft_validation(self):
        for steps in (
            [{'kind':'volume','value':True}],
            [{'kind':'volume','value':101}],
            [{'kind':'timer','value':20}],
            [{'kind':'power','value':None}],
            [{'kind':'study','value':None}]*2,
        ):
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                validate_draft({'name':'test','steps':steps})
        self.assertEqual(validate_draft({'name':' Focus ','steps':[{'kind':'timer','value':5}]}),
                         {'name':'Focus','steps':[{'kind':'timer','value':5}]})

    def test_build_change_then_restart(self):
        with TemporaryDirectory() as tmp:
            target=Path(tmp)/'server.py'
            target.write_text('old')
            running=BuildStatus(tmp)
            self.assertFalse(running.public()['restartNeeded'])
            target.write_text('new content')
            with patch('panel_extras.time.monotonic',return_value=running.checked+5):
                self.assertTrue(running.public()['restartNeeded'])
                self.assertNotEqual(running.public()['running'],running.public()['onDisk'])
            self.assertFalse(BuildStatus(tmp).public()['restartNeeded'])
