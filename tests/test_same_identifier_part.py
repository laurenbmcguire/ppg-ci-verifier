"""A blank part number is suggested from other rows of the same report that carry the same identifier."""
import tempfile
import unittest

from hosting.spreadsheet_inbox import SpreadsheetInbox
from tests.eos_fixture import ROWS, build

NAME = '2230-OWENS-BASCO - EOS - 10.07.26.xlsx'
# rows 16.. on '1st Shift': column D is Part number, column E is Identifier / lot
REPEAT = [ROWS[0], ROWS[1], (ROWS[0][0], '', 10, 0, '', ''), ROWS[2]]          # row 18 repeats row 16's identifier, no part


class SameIdentifier(unittest.TestCase):
    def props(self, rows, overrides=None):
        inbox = SpreadsheetInbox(tempfile.mkdtemp())
        item = inbox.ingest(NAME, build(rows=rows, overrides=overrides))
        return {(p['sheet'], p['cell']): p for p in inbox.fix_proposals(item['file_hash'])['proposals']}

    def test_blank_part_is_suggested_from_the_same_identifier(self):
        got = self.props(REPEAT)[('1st Shift', 'D18')]
        self.assertEqual((got['after'], got['source'], got['sure']), ('80139189', 'Suggested', False))
        self.assertIn('identifier 8010808539', got['reason'])
        self.assertIn('1st Shift row 16', got['reason'])

    def test_it_is_never_selected_for_a_person(self):
        self.assertFalse(self.props(REPEAT)[('1st Shift', 'D18')]['recommendation_eligible'])

    def test_nothing_is_suggested_when_the_other_rows_disagree(self):
        rows = [ROWS[0], (ROWS[0][0], '99999999', 5, 0, '', ''), (ROWS[0][0], '', 10, 0, '', ''), ROWS[2]]
        self.assertNotIn(('1st Shift', 'D18'), self.props(rows))

    def test_nothing_is_suggested_from_a_different_identifier(self):
        rows = [ROWS[0], ROWS[1], ('8019999999', '', 10, 0, '', ''), ROWS[2]]
        self.assertNotIn(('1st Shift', 'D18'), self.props(rows))

    def test_a_blank_identifier_suggests_nothing(self):
        rows = [ROWS[0], ROWS[1], ('', '', 10, 0, '', ''), ROWS[2]]
        self.assertNotIn(('1st Shift', 'D18'), self.props(rows))

    def test_identifiers_written_with_dashes_or_spaces_are_the_same(self):
        rows = [ROWS[0], ROWS[1], ('8010-808539 ', '', 10, 0, '', ''), ROWS[2]]
        self.assertEqual(self.props(rows)[('1st Shift', 'D18')]['after'], '80139189')

    def test_a_filled_part_number_is_left_alone(self):
        self.assertNotIn(('1st Shift', 'D16'), self.props(REPEAT))


if __name__ == '__main__':
    unittest.main()
