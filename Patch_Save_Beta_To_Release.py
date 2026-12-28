#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Правит опыт и очки навыков в сейве Andor's Trail и пересчитывает чексумму."""

import re
import sys
from at_save import Savegame, dump

SRC = sys.argv[1] if len(sys.argv) > 1 else 'savegame1'
DST = sys.argv[2] if len(sys.argv) > 2 else 'savegame1_patched'
NEW_EXP = 65000000
NEW_SKILL_POINTS = 6000

with open(SRC, 'rb') as f:
    sg = Savegame(f.read())

dump(sg, "ДО правки: " + SRC)
assert sg.checksum == sg.computed_checksum, "исходная чексумма не сходится — правка отменена"

# 1. Правим два целочисленных поля по найденным смещениям.
sg.set_i32(sg.off_total_exp, NEW_EXP)
sg.set_i32(sg.off_skill_points, NEW_SKILL_POINTS)

# 2. Обновляем строку заголовка (она видна в списке сохранений; в чексумму не входит).
new_info = re.sub(r'(?<![\d])%d(?=\s*опыт)' % sg.total_exp, str(NEW_EXP), sg.display_info)
if new_info == sg.display_info:
    new_info = sg.display_info.replace('%d опыта' % sg.total_exp, '%d опыта' % NEW_EXP)
sg.replace_display_info(new_info)

# 3. Пересчитываем чексумму по изменённым данным.
sg2 = Savegame(bytes(sg.data))
sg2.set_checksum(sg2.computed_checksum)

# 4. Контрольная перепроверка результата.
final = Savegame(bytes(sg2.data))
dump(final, "ПОСЛЕ правки: " + DST)

assert final.total_exp == NEW_EXP
assert final.skill_points == NEW_SKILL_POINTS
assert final.checksum == final.computed_checksum
assert final.trailing == 0
assert final.stat_altered is False

with open(DST, 'wb') as f:
    f.write(bytes(final.data))
print("\nЗаписано: %s (%d байт)" % (DST, len(final.data)))
