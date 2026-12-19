import json
import os
import sys
import unittest
from unittest import mock

from sink_rr_check import cli


class Capture:
    def __init__(self):
        self.value = ''

    def write(self, value):
        self.value += value

    def flush(self):
        pass


class Tests(unittest.TestCase):
    def run_main(self, args):
        out, err = Capture(), Capture()
        with mock.patch.object(sys, 'argv', ['sink-rr-check'] + args), mock.patch.object(sys, 'stdout', out), mock.patch.object(sys, 'stderr', err):
            status = cli.main()
        return status, out.value, err.value

    def test_clean_sample(self):
        self.assertEqual(self.run_main(['samples/clean.txt']), (0, 'sink 1 1 1\n', ''))

    def test_failing_sample(self):
        self.assertEqual(self.run_main(['samples/failing.txt']), (1, 'error bad-coding\n', ''))

    def test_clean_stdout_md5(self):
        with os.popen("python3 -B -m sink_rr_check samples/clean.txt | md5sum") as pipe:
            self.assertEqual(pipe.read().split()[0], 'b99123d9428a0b3750174efa667f0948')

    def test_failing_stdout_md5(self):
        with os.popen("python3 -B -m sink_rr_check samples/failing.txt | md5sum") as pipe:
            self.assertEqual(pipe.read().split()[0], 'bc696f4d0ff9a759c5d4024d3d351dc9')

    def test_help_short(self):
        with mock.patch.object(os, 'open') as opened:
            self.assertEqual(self.run_main(['-h'])[0], 0)
            opened.assert_not_called()

    def test_help_long(self):
        with mock.patch.object(os, 'open') as opened:
            self.assertEqual(self.run_main(['--help'])[0], 0)
            opened.assert_not_called()

    def test_help_columns_40_and_80(self):
        for width in ('40', '80'):
            with mock.patch.object(os, 'environ', {'COLUMNS': width}):
                status, out, err = self.run_main(['--help'])
            self.assertEqual((status, ' '.join(out.split()), err), (0, cli.USAGE + ' ' + cli.DESCRIPTION, ''))

    def test_usage_no_args(self):
        self.assertEqual(self.run_main([]), (2, '', cli.USAGE + '\n'))

    def test_usage_two_paths(self):
        with mock.patch.object(os, 'open') as opened:
            self.assertEqual(self.run_main(['a', 'b']), (2, '', cli.USAGE + ' a b\n'))
            opened.assert_not_called()

    def test_usage_dash_not_opened(self):
        with mock.patch.object(os, 'open') as opened:
            self.assertEqual(self.run_main(['-']), (2, '', cli.USAGE + ' -\n'))
            opened.assert_not_called()

    def test_usage_flag_with_newline(self):
        arg = '-x' + chr(10) + 'y'
        self.assertEqual(self.run_main([arg]), (2, '', cli.USAGE + ' ' + json.dumps(arg)[1:-1] + '\n'))

    def test_unknown_flag_not_opened(self):
        with mock.patch.object(os, 'open') as opened:
            self.assertEqual(self.run_main(['--unknown'])[0], 2)
            opened.assert_not_called()

    def test_missing_path_unreadable(self):
        with mock.patch.object(os, 'lstat', side_effect=OSError):
            self.assertEqual(self.run_main(['missing']), (1, 'error unreadable: missing\n', ''))
        path = 'missing'
        regular = mock.Mock(st_mode=0o100644)
        with mock.patch.object(os, 'lstat', return_value=regular), mock.patch.object(os, 'open', side_effect=OSError(40, 'symlink')) as opened:
            self.assertEqual(self.run_main([path]), (1, 'error unreadable: missing\n', ''))
            opened.assert_called_once_with(path, os.O_RDONLY | os.O_NOFOLLOW)
        with mock.patch.object(os, 'lstat', return_value=regular), mock.patch.object(os, 'open', side_effect=OSError(13, 'unreadable')):
            self.assertEqual(self.run_main([path]), (1, 'error unreadable: missing\n', ''))

    def test_missing_path_newline_unreadable(self):
        path = 'missing' + chr(10) + 'path'
        with mock.patch.object(os, 'lstat', side_effect=OSError):
            self.assertEqual(self.run_main([path]), (1, 'error unreadable: ' + json.dumps(path)[1:-1] + '\n', ''))

    def test_directory_unreadable(self):
        self.assertEqual(self.run_main(['samples']), (1, 'error unreadable: samples\n', ''))

    def test_symlink(self):
        path = 'link' + chr(10) + 'name'
        with mock.patch.object(os, 'lstat', return_value=mock.Mock(st_mode=0o120000)), mock.patch.object(os, 'open') as opened:
            self.assertEqual(self.run_main([path]), (1, 'error symlink: ' + json.dumps(path)[1:-1] + '\n', ''))
            opened.assert_not_called()

    def test_module_main(self):
        for sample, expected in [('clean', 'sink 1 1 1\n'), ('failing', 'error bad-coding\n')]:
            pipe = os.popen('python3 -B -m sink_rr_check samples/' + sample + '.txt')
            self.assertEqual(pipe.read(), expected)
            self.assertEqual(pipe.close(), None if sample == 'clean' else 256)

    def test_module_cli(self):
        for sample, expected in [('clean', 'sink 1 1 1\n'), ('failing', 'error bad-coding\n')]:
            pipe = os.popen('python3 -B -m sink_rr_check.cli samples/' + sample + '.txt')
            self.assertEqual(pipe.read(), expected)
            self.assertEqual(pipe.close(), None if sample == 'clean' else 256)


def line(text):
    return text.encode('latin-1')


CASES = {
    'no_trailing_lf': ('1 1 AA==', 'sink 1 1 1'),
    'crlf_trailing': ('1 1 AA==' + chr(13) + chr(10), 'sink 1 1 1'),
    'bare_cr_bad_shape': ('1 1 AA==' + chr(13), 'error bad-shape'),
    'extra_lf_bad_shape': ('1 1 AA==' + chr(10) * 2, 'error bad-shape'),
    'lf_in_middle_bad_shape': ('1 1' + chr(10) + 'AA==', 'error bad-shape'),
    'cr_in_middle_bad_shape': ('1 1' + chr(13) + 'AA==', 'error bad-shape'),
    'tab_separators': ('1' + chr(9) + '1' + chr(9) + 'AA==', 'sink 1 1 1'),
    'repeated_separators': ('1 ' + chr(9) + ' 1   AA==', 'sink 1 1 1'),
    'surrounding_space': ('  1 1 AA==  ', 'sink 1 1 1'),
    'empty_bad_shape': ('', 'error bad-shape'),
    'whitespace_only_bad_shape': (' ' + chr(9) + ' ', 'error bad-shape'),
    'one_token_bad_shape': ('1', 'error bad-shape'),
    'one_token_trailing_space_bad_shape': ('1 ', 'error bad-shape'),
    'paren_in_data_bad_shape': ('1 1 AA(==', 'error bad-shape'),
    'open_paren_first_bad_shape': ('( 1 1', 'error bad-shape'),
    'close_paren_bad_shape': ('1 1 )', 'error bad-shape'),
    'paren_inside_digits_bad_shape': ('12(3 1', 'error bad-shape'),
    'leading_zeros_print': ('01 02 AA==', 'sink 1 2 1'),
    'three_digit_zeros_print': ('001 002', 'sink 1 2 0'),
    'coding_000_bad_coding': ('000 1', 'error bad-coding'),
    'subcoding_00_bad_subcoding': ('1 00', 'error bad-subcoding'),
    'subcoding_000_bad_subcoding': ('1 000', 'error bad-subcoding'),
    'subcoding_00_on_64_prints_0': ('64 00', 'sink 64 0 0'),
    'four_digits_bad_length': ('0000 1', 'error bad-length'),
    'subcoding_four_digits_bad_length': ('1 0000', 'error bad-length'),
    '0255_bad_length': ('0255 1', 'error bad-length'),
    '256_bad_range': ('256 1', 'error bad-range'),
    '999_bad_range': ('999 1', 'error bad-range'),
    'subcoding_256_bad_range': ('1 256', 'error bad-range'),
    '256_hides_later_token': ('256 xyz', 'error bad-range'),
    'plus_bad_digits': ('+1 1', 'error bad-digits'),
    'minus_bad_digits': ('-1 1', 'error bad-digits'),
    'letter_bad_digits': ('1a 1', 'error bad-digits'),
    'plus_alone_bad_digits': ('+ 1', 'error bad-digits'),
    'letters_hide_length': ('abc 0000', 'error bad-digits'),
    'long_token_with_letter_bad_digits': ('1234a 1', 'error bad-digits'),
    'vertical_tab_in_number_bad_digits': ('1' + chr(11) + ' 1', 'error bad-digits'),
    'nul_in_number_bad_digits': ('1' + chr(0) + ' 1', 'error bad-digits'),
    'non_ascii_digit_bad_digits': (chr(0xd9) + chr(0xa1) + ' 1', 'error bad-digits'),
    'leading_sink_bad_digits': ('SINK 1 1', 'error bad-digits'),
    'coding_0_bad_coding': ('0 1', 'error bad-coding'),
    'coding_4_bad_coding': ('4 1', 'error bad-coding'),
    'coding_62_bad_coding': ('62 1', 'error bad-coding'),
    'coding_255_bad_coding': ('255 1', 'error bad-coding'),
    'coding_1_empty_passes': ('1 1', 'sink 1 1 0'),
    'coding_2_sub_0_bad_subcoding': ('2 0', 'error bad-subcoding'),
    'coding_2_sub_255_bad_subcoding': ('2 255', 'error bad-subcoding'),
    'coding_2_sub_1_passes': ('2 1', 'sink 2 1 0'),
    'coding_3_passes': ('3 1', 'sink 3 1 0'),
    'coding_3_sub_0_bad_subcoding': ('3 0', 'error bad-subcoding'),
    'coding_3_sub_255_bad_subcoding': ('3 255', 'error bad-subcoding'),
    'coding_63_sub_0_bad_subcoding': ('63 0', 'error bad-subcoding'),
    'coding_63_sub_255_bad_subcoding': ('63 255', 'error bad-subcoding'),
    'coding_63_sub_1_passes': ('63 1', 'sink 63 1 0'),
    'coding_63_sub_254_passes': ('63 254', 'sink 63 254 0'),
    'coding_1_sub_255_bad_subcoding': ('1 255', 'error bad-subcoding'),
    'coding_253_sub_255_passes': ('253 255', 'sink 253 255 0'),
    'reserved_coding_hides_padding': ('0 1 A', 'error bad-coding'),
    'reserved_subcoding_hides_padding': ('1 0 A', 'error bad-subcoding'),
    'ignored_bang_is_empty': ('1 1 !!!', 'sink 1 1 0'),
    'split_quantum': ('1 1 A A = =', 'sink 1 1 1'),
    'aaaa_three_octets': ('1 1 AAAA', 'sink 1 1 3'),
    'one_pad_two_octets': ('1 1 AAA=', 'sink 1 1 2'),
    'spare_bits_pass': ('1 1 AB==', 'sink 1 1 1'),
    'plus_and_slash': ('1 1 +/+/', 'sink 1 1 3'),
    'lowercase_passes': ('1 1 aa==', 'sink 1 1 1'),
    'ignored_byte_between': ('1 1 A!A==', 'sink 1 1 1'),
    'dash_ignored': ('1 1 AA==-', 'sink 1 1 1'),
    'dot_ignored': ('1 1 .', 'sink 1 1 0'),
    'underscore_ignored': ('1 1 _', 'sink 1 1 0'),
    'semicolon_does_not_drop_tail': ('1 1 AA==;AA', 'error bad-padding'),
    'semicolon_before_ignored_bytes': ('1 1 AA==;!!', 'sink 1 1 1'),
    'high_byte_ignored': ('1 1 AA==' + chr(128), 'sink 1 1 1'),
    'vertical_tab_in_data_ignored': ('1 1 AA==' + chr(11), 'sink 1 1 1'),
    'nul_in_data_ignored': ('1 1 AA==' + chr(0), 'sink 1 1 1'),
    'form_feed_in_data_ignored': ('1 1 AA==' + chr(12), 'sink 1 1 1'),
    'eighty_a_passes': ('1 1 ' + 'A' * 80, 'sink 1 1 60'),
    'single_alphabet_char_bad_padding': ('1 1 A', 'error bad-padding'),
    'three_chars_bad_padding': ('1 1 AAA', 'error bad-padding'),
    'three_equals_bad_padding': ('1 1 ===', 'error bad-padding'),
    'four_equals_bad_padding': ('1 1 ====', 'error bad-padding'),
    'three_pads_bad_padding': ('1 1 A===', 'error bad-padding'),
    'equals_before_suffix_bad_padding': ('1 1 =A==', 'error bad-padding'),
    'two_equals_bad_padding': ('1 1 ==', 'error bad-padding'),
    'lone_equals_bad_padding': ('1 1 =', 'error bad-padding'),
    'short_one_pad_bad_padding': ('1 1 AA=', 'error bad-padding'),
    'equals_in_middle_bad_padding': ('1 1 A=A=', 'error bad-padding'),
    'cap_exact_passes': ('1 1 ' + 'A' * 262140, 'sink 1 1 196605'),
    'cap_one_token_bad_shape': ('A' * 262144, 'error bad-shape'),
    'cap_plus_one_too_large': ('A' * 262145, 'error too-large'),
}

MULTI = {
    'coding_65_reserved_subcodings': [('65 0', 'error bad-subcoding'), ('65 255', 'error bad-subcoding')],
    'coding_65_sub_5_and_6_pass': [('65 5', 'sink 65 5 0'), ('65 6', 'sink 65 6 0')],
    'coding_66_reserved_subcodings': [('66 0', 'error bad-subcoding'), ('66 255', 'error bad-subcoding')],
    'coding_66_sub_4_and_5_pass': [('66 4', 'sink 66 4 0'), ('66 5', 'sink 66 5 0')],
    'asn_boundaries_pass': [('1 ' + str(n), 'sink 1 ' + str(n) + ' 0') for n in (5, 6, 253, 254)],
    'coding_64_accepts_ends': [('64 0', 'sink 64 0 0'), ('64 255 AA==', 'sink 64 255 1')],
    'coding_67_accepts_ends': [('67 0', 'sink 67 0 0'), ('67 255', 'sink 67 255 0')],
    'coding_254_accepts_ends': [('254 0', 'sink 254 0 0'), ('254 255', 'sink 254 255 0')],
}


def make_test(cases):
    def test(self):
        for data, expected in cases:
            with self.subTest(data=data[:40]):
                self.assertEqual(cli.check_line(line(data)), expected + '\n')
    return test


for name, case in CASES.items():
    setattr(Tests, 'test_' + name, make_test([case]))
for name, cases in MULTI.items():
    setattr(Tests, 'test_' + name, make_test(cases))
