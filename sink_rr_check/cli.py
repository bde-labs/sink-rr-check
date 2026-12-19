import json
import os
import sys


USAGE = 'usage: sink-rr-check <file>'
DESCRIPTION = 'Check one saved SINK presentation line: two coding octets and base64 data.'


def check_line(data: bytes) -> str:
    if len(data) > 262144:
        return 'error too-large\n'
    if b'(' in data or b')' in data:
        return 'error bad-shape\n'
    if data.endswith(b'\n'):
        data = data[:-1]
        if data.endswith(b'\r'):
            data = data[:-1]
    if b'\n' in data or b'\r' in data:
        return 'error bad-shape\n'
    tokens = data.replace(b'\t', b' ').split(b' ')
    tokens = [token for token in tokens if token]
    if len(tokens) < 2:
        return 'error bad-shape\n'
    numbers = []
    for token in tokens[:2]:
        if any(byte < 48 or byte > 57 for byte in token):
            return 'error bad-digits\n'
        if len(token) > 3:
            return 'error bad-length\n'
        value = int(token)
        if value > 255:
            return 'error bad-range\n'
        numbers.append(value)
    coding, subcoding = numbers
    if coding == 0 or 4 <= coding <= 62 or coding == 255:
        return 'error bad-coding\n'
    if coding in (1, 2, 3, 63, 65, 66) and subcoding in (0, 255):
        return 'error bad-subcoding\n'
    alphabet = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/='
    kept = bytes(byte for token in tokens[2:] for byte in token if byte in alphabet)
    core = kept.rstrip(b'=')
    padding = len(kept) - len(core)
    if padding > 2 or b'=' in core or len(kept) % 4:
        return 'error bad-padding\n'
    length = (len(core) // 4) * 3 + (3 - padding if padding else 0)
    return f'sink {coding} {subcoding} {length}\n'


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 1 and args[0] in ('-h', '--help'):
        print(USAGE)
        print(DESCRIPTION)
        return 0
    if len(args) != 1 or args[0].startswith('-'):
        suffix = ''.join(' ' + json.dumps(arg)[1:-1] for arg in args)
        print(USAGE + suffix, file=sys.stderr)
        return 2
    path = args[0]
    try:
        stat = os.lstat(path)
        if stat.st_mode & 0o170000 == 0o120000:
            print('error symlink: ' + json.dumps(path)[1:-1])
            return 1
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            data = b''
            while len(data) <= 262144:
                part = os.read(fd, 262145 - len(data))
                if not part:
                    break
                data += part
        finally:
            os.close(fd)
    except OSError:
        print('error unreadable: ' + json.dumps(path)[1:-1])
        return 1
    result = check_line(data)
    sys.stdout.write(result)
    return 1 if result.startswith('error ') else 0


if __name__ == '__main__':
    sys.exit(main())
