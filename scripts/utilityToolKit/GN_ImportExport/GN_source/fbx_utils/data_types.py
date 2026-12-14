# SPDX-FileCopyrightText: 2006-2012 assimp team
# SPDX-FileCopyrightText: 2013 Blender Foundation
#
# SPDX-License-Identifier: GPL-2.0-or-later

BOOL = b'B'[0]
CHAR = b'C'[0]
INT8 = b'Z'[0]
INT16 = b'Y'[0]
INT32 = b'I'[0]
INT64 = b'L'[0]
FLOAT32 = b'F'[0]
FLOAT64 = b'D'[0]
BYTES = b'R'[0]
STRING = b'S'[0]
INT32_ARRAY = b'i'[0]
INT64_ARRAY = b'l'[0]
FLOAT32_ARRAY = b'f'[0]
FLOAT64_ARRAY = b'd'[0]
BOOL_ARRAY = b'b'[0]
BYTE_ARRAY = b'c'[0]

# Some other misc defines
# Known combinations so far - supposed meaning: A = animatable, A+ = animated, U = UserProp
# VALID_NUMBER_FLAGS = {b'A', b'A+', b'AU', b'A+U'}  # Not used...

# array types - actual length may vary (depending on underlying C implementation)!
# Python 2 has no ``array.typecodes`` and on Windows offers no 8-byte integer
# typecode at all, so probe each candidate instead of assuming they exist.
import array

# For now, bytes and bool are assumed always 1byte.
ARRAY_BOOL = 'b'
ARRAY_BYTE = 'B'


def _array_typecodes():
    codes = getattr(array, 'typecodes', None)
    if codes:
        return set(codes)
    result = set()
    for code in 'cbBuhHiIlLfdqQ':
        try:
            array.array(code)
        except (ValueError, TypeError):
            continue
        result.add(code)
    return result


_ARRAY_TYPECODES = _array_typecodes()


def _find_array_type(size, candidates):
    for code in candidates:
        if code not in _ARRAY_TYPECODES:
            continue
        try:
            if array.array(code).itemsize == size:
                return code
        except (ValueError, TypeError):
            continue
    return None


ARRAY_INT32 = _find_array_type(4, 'il')
ARRAY_INT64 = _find_array_type(8, 'ql')
ARRAY_FLOAT32 = _find_array_type(4, 'f')
ARRAY_FLOAT64 = _find_array_type(8, 'd')
