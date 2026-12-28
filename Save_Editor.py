#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Парсер/редактор файлов сохранения Andor's Trail (fileversion >= 81).
Структура воспроизведена по исходникам игры:
  Savegames.FileHeader, MapCollection, PredefinedMap, MonsterSpawnArea,
  Monster, Loot, ItemContainer, ModelContainer, Player, InterfaceData,
  GameStatistics, WorldData, ChecksumBuilder.
"""

import struct
import hashlib
import sys


class Reader:
    def __init__(self, data):
        self.d = data
        self.p = 0

    def raw(self, n):
        b = self.d[self.p:self.p + n]
        if len(b) != n:
            raise EOFError("out of data at %d" % self.p)
        self.p += n
        return b

    def i32(self):
        off = self.p
        return struct.unpack('>i', self.raw(4))[0], off

    def i64(self):
        off = self.p
        return struct.unpack('>q', self.raw(8))[0], off

    def f32raw(self):
        return self.raw(4)

    def boolean(self):
        return self.raw(1)[0] != 0

    def utf(self):
        n = struct.unpack('>H', self.raw(2))[0]
        return self.raw(n).decode('utf-8')


class Checksum:
    """Повторяет com.gpl.rpg.AndorsTrail.model.ChecksumBuilder (big-endian)."""

    def __init__(self):
        self.buf = bytearray()

    def i(self, v):
        self.buf += struct.pack('>i', v)

    def l(self, v):
        self.buf += struct.pack('>q', v)

    def b(self, v):
        self.buf += b'\x01' if v else b'\x00'

    def f(self, raw4):
        self.buf += raw4

    def s(self, v):
        enc = v.encode('utf-8')
        self.i(len(enc))
        self.buf += enc

    def digest(self):
        return hashlib.sha256(bytes(self.buf)).digest()


class Savegame:
    def __init__(self, data):
        self.data = bytearray(data)
        self.parse()

    # ---------- элементарные структуры ----------

    def _range(self, r, cs):
        mx, _ = r.i32()
        cur, _ = r.i32()
        cs.i(mx)
        cs.i(cur)

    def _coord(self, r, cs):
        x, _ = r.i32()
        y, _ = r.i32()
        cs.i(x)
        cs.i(y)

    def _conditions(self, r, cs):
        n, _ = r.i32()
        cs.i(n)
        for _ in range(n):
            cid = r.utf()
            mag, _ = r.i32()
            dur, _ = r.i32()
            cs.s(cid)
            cs.i(mag)
            cs.i(dur)

    def _item_container(self, r, cs):
        n, _ = r.i32()
        cs.i(n)
        for _ in range(n):
            iid = r.utf()
            q, _ = r.i32()
            cs.s(iid)
            cs.i(q)

    # ---------- карты ----------

    def _monster(self, r, cs):
        type_id = r.utf()
        cs.s(type_id)
        has_traits = r.boolean()
        cs.b(has_traits)
        if has_traits:
            for _ in range(3):                       # attackCost, attackChance, criticalSkill
                v, _ = r.i32()
                cs.i(v)
            cs.f(r.f32raw())                         # criticalMultiplier
            self._range(r, cs)                       # damagePotential
            for _ in range(2):                       # blockChance, damageResistance
                v, _ = r.i32()
                cs.i(v)
        self._range(r, cs)                           # ap
        self._range(r, cs)                           # health
        self._coord(r, cs)                           # position
        self._conditions(r, cs)
        mc, _ = r.i32()                              # moveCost
        cs.i(mc)
        fa = r.boolean()                             # forceAggressive
        cs.b(fa)
        has_shop = r.boolean()
        cs.b(has_shop)
        if has_shop:
            self._item_container(r, cs)

    def _map(self, r, cs):
        has_data = r.boolean()
        cs.b(has_data)
        if has_data:
            n_areas, _ = r.i32()
            cs.i(n_areas)
            for _ in range(n_areas):
                area_id = r.utf()
                cs.s(area_id)
                spawning = r.boolean()
                cs.b(spawning)
                cnt, _ = r.i32()
                cs.i(cnt)
                for _ in range(cnt):
                    self._monster(r, cs)
            n_groups, _ = r.i32()
            cs.i(n_groups)
            for _ in range(n_groups):
                cs.s(r.utf())
            n_bags, _ = r.i32()
            cs.i(n_bags)
            for _ in range(n_bags):
                exp, _ = r.i32()
                gold, _ = r.i32()
                cs.i(exp)
                cs.i(gold)
                self._item_container(r, cs)
                self._coord(r, cs)
                vis = r.boolean()
                cs.b(vis)
            has_filter = r.boolean()
            cs.b(has_filter)
            if has_filter:
                cs.s(r.utf())
            lvt, _ = r.i64()
            cs.l(lvt)
        visited = r.boolean()
        cs.b(visited)
        cs.s(r.utf())                                # lastSeenLayoutHash

    # ---------- игрок ----------

    def _player(self, r, cs):
        r.i32()                                      # baseTraits.iconID  — вне чексуммы
        r.i32()                                      # mapIconID          — вне чексуммы
        for _ in range(2):                           # maxAP, maxHP
            v, _ = r.i32()
            cs.i(v)
        self.player_name = r.utf()                   # name — вне чексуммы
        for _ in range(4):                           # moveCost, attackCost, attackChance, criticalSkill
            v, _ = r.i32()
            cs.i(v)
        cs.f(r.f32raw())                             # criticalMultiplier
        self._range(r, cs)                           # damagePotential
        for _ in range(3):                           # blockChance, damageResistance, baseTraits.moveCost
            v, _ = r.i32()
            cs.i(v)
        self._range(r, cs)                           # ap
        self._range(r, cs)                           # health
        self._coord(r, cs)                           # position
        self._conditions(r, cs)                      # conditions
        self._conditions(r, cs)                      # immunities
        self._coord(r, cs)                           # lastPosition
        self._coord(r, cs)                           # nextPosition

        self.level, self.off_level = r.i32()
        cs.i(self.level)
        self.total_exp, self.off_total_exp = r.i32()
        cs.i(self.total_exp)

        # inventory
        self._item_container(r, cs)
        self.gold, self.off_gold = r.i32()
        cs.i(self.gold)
        n_worn, _ = r.i32()
        cs.i(n_worn)
        worn = []
        for _ in range(n_worn):
            if r.boolean():
                worn.append(r.utf())
        n_quick, _ = r.i32()
        for w in worn:
            cs.s(w)
        cs.i(n_quick)
        quick = []
        for _ in range(n_quick):
            if r.boolean():
                quick.append(r.utf())
        for q in quick:
            cs.s(q)

        for _ in range(2):                           # useItemCost, reequipCost
            v, _ = r.i32()
            cs.i(v)

        n_skills, _ = r.i32()
        cs.i(n_skills)
        self.skills = []
        for _ in range(n_skills):
            sid, _ = r.i32()
            lvl, _ = r.i32()
            cs.i(sid)
            cs.i(lvl)
            self.skills.append((sid, lvl))

        self.spawn_map = r.utf()
        self.spawn_place = r.utf()
        cs.s(self.spawn_map)
        cs.s(self.spawn_place)

        n_quests, _ = r.i32()
        cs.i(n_quests)
        for _ in range(n_quests):
            qid = r.utf()
            cs.s(qid)
            n_prog, _ = r.i32()
            cs.i(n_prog)
            for _ in range(n_prog):
                p, _ = r.i32()
                cs.i(p)

        self.skill_points, self.off_skill_points = r.i32()
        cs.i(self.skill_points)

        n_align, _ = r.i32()
        cs.i(n_align)
        for _ in range(n_align):
            f = r.utf()
            v, _ = r.i32()
            cs.s(f)
            cs.i(v)

        self.player_id = r.utf()
        self.saved_version, _ = r.i64()
        cs.s(self.player_id)
        cs.l(self.saved_version)

    # ---------- полный разбор ----------

    def parse(self):
        r = Reader(self.data)
        cs_maps = Checksum()
        cs_model = Checksum()

        # --- FileHeader ---
        self.fileversion, _ = r.i32()
        if self.fileversion < 81:
            raise ValueError("поддерживается fileversion >= 81, в файле %d" % self.fileversion)
        self.hdr_player_name = r.utf()
        self.off_display_info = r.p
        self.display_info = r.utf()
        self.end_display_info = r.p
        r.i32()                                      # iconID
        self.is_dead = r.boolean()
        self.unlimited_saves = r.boolean()
        self.hdr_player_id = r.utf()
        self.hdr_saved_version, _ = r.i64()
        self.hdr_altered = r.boolean()

        # --- MapCollection ---
        n_maps, _ = r.i32()
        cs_maps.i(n_maps)
        for _ in range(n_maps):
            name = r.utf()
            cs_maps.s(name)
            self._map(r, cs_maps)

        # --- ModelContainer ---
        self._player(r, cs_model)
        self.current_map = r.utf()
        cs_model.s(self.current_map)

        # InterfaceData
        vis = r.boolean()
        combat = r.boolean()
        cs_model.b(vis)
        cs_model.b(combat)
        has_sel = r.boolean()
        cs_model.b(has_sel)
        if has_sel:
            self._coord(r, cs_model)
        cs_model.s(r.utf())                          # selectedTabHeroInfo

        # GameStatistics
        deaths, _ = r.i32()
        cs_model.i(deaths)
        n_mon, _ = r.i32()
        cs_model.i(n_mon)
        for _ in range(n_mon):
            k = r.utf()
            v, _ = r.i32()
            cs_model.s(k)
            cs_model.i(v)
        n_items, _ = r.i32()
        cs_model.i(n_items)
        for _ in range(n_items):
            k = r.utf()
            v, _ = r.i32()
            cs_model.s(k)
            cs_model.i(v)
        spent, _ = r.i32()
        start_lives, _ = r.i32()
        cs_model.i(spent)
        cs_model.i(start_lives)
        unlimited = r.boolean()
        cs_model.b(unlimited)
        altered = r.boolean()
        cs_model.b(altered)
        self.stat_altered = altered
        cs_len, _ = r.i32()
        self.off_checksum = r.p
        self.checksum = bytes(r.raw(cs_len))

        # WorldData
        world_time, _ = r.i64()
        cs_model.l(world_time)
        n_timers, _ = r.i32()
        cs_model.i(n_timers)
        for _ in range(n_timers):
            k = r.utf()
            v, _ = r.i64()
            cs_model.s(k)
            cs_model.l(v)

        self.trailing = len(self.data) - r.p
        self.computed_checksum = hashlib.sha256(
            bytes(cs_model.buf) + bytes(cs_maps.buf)).digest()

    # ---------- правка ----------

    def set_i32(self, offset, value):
        self.data[offset:offset + 4] = struct.pack('>i', value)

    def set_checksum(self, digest):
        self.data[self.off_checksum:self.off_checksum + len(digest)] = digest

    def replace_display_info(self, new_text):
        enc = new_text.encode('utf-8')
        head = self.data[:self.off_display_info]
        tail = self.data[self.end_display_info:]
        delta = self.off_display_info + 2 + len(enc) - self.end_display_info
        self.data = bytearray(head + struct.pack('>H', len(enc)) + enc + tail)
        return delta


def dump(sg, title):
    print("== %s ==" % title)
    print("  fileversion       : %d" % sg.fileversion)
    print("  имя персонажа     : %s" % sg.player_name)
    print("  строка в списке   : %s" % sg.display_info)
    print("  уровень           : %d   (смещение %d / 0x%X)" % (sg.level, sg.off_level, sg.off_level))
    print("  опыт (totalExp)   : %d   (смещение %d / 0x%X)" % (sg.total_exp, sg.off_total_exp, sg.off_total_exp))
    print("  очки навыков      : %d   (смещение %d / 0x%X)" % (sg.skill_points, sg.off_skill_points, sg.off_skill_points))
    print("  золото            : %d   (смещение %d / 0x%X)" % (sg.gold, sg.off_gold, sg.off_gold))
    print("  прокачано навыков : %s" % (sg.skills or "нет"))
    print("  текущая карта     : %s" % sg.current_map)
    print("  флаг 'изменён'    : %s" % sg.stat_altered)
    print("  хвост после конца : %d байт" % sg.trailing)
    print("  чексумма в файле  : %s" % sg.checksum.hex())
    print("  чексумма расчёт   : %s" % sg.computed_checksum.hex())
    print("  совпадение        : %s" % (sg.checksum == sg.computed_checksum))


if __name__ == '__main__':
    with open(sys.argv[1], 'rb') as f:
        sg = Savegame(f.read())
    dump(sg, sys.argv[1])
