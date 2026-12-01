# -*- coding: utf-8 -*-
"""
ПЕППА-СИТИ 3D — открытый мир на Ursina
Управление:
  WASD — ходьба / вождение        Мышь — камера
  E     — сесть/выйти из машины    ЛКМ — стрелять
  R     — ограбить магазин         1/2/3 — пистолет / дробовик / RPG
  Shift — бег                     Esc — пауза
Запуск:  pip install ursina   ->   python peppa_city.py
"""
import math
import os
import random

from ursina import *
from ursina.prefabs.sky import Sky

for _font in ('C:/Windows/Fonts/arial.ttf',
              'C:/Windows/Fonts/segoeui.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
              '/System/Library/Fonts/Supplemental/Arial.ttf'):
    if os.path.exists(_font):
        Text.default_font = _font
        break

app = Ursina(title='ПЕППА-СИТИ 3D')
window.color = color.rgb32(110, 170, 255)
Sky()

random.seed(7)

WORLD = 90          # половина размера мира
ROAD_W = 8

# --------------------------------------------------------------------------- HUD
money = 0
health = 100
wanted = 0
current_gun = 0      # 0 пистолет, 1 дробовик, 2 RPG
ammo = [12, 6, 2]
GUNS = [('Пистолет', 34, 0.25), ('Дробовик', 12, 0.8), ('RPG', 120, 1.5)]
broom = 1            # метлы — валюта завода
buckwheat = 0        # гречка
condensed = 0        # сгущёнка (Спущенка)
salary_t = 20        # таймер зарплаты
fight = None         # идущая драка мамы
fight_cd = 0.0

money_txt = Text('Деньги: $0', position=window.top_left + Vec2(0.02, -0.06), scale=1.4, color=color.yellow)
health_txt = Text('Здоровье: 100', position=window.top_left + Vec2(0.02, -0.11), scale=1.2, color=color.orange)
wanted_txt = Text('', position=window.top_left + Vec2(0.02, -0.16), scale=1.2, color=color.red)
gun_txt = Text('Пистолет  (12)', position=window.top_left + Vec2(0.02, -0.21), scale=1.2, color=color.white)
hint_txt = Text('', position=window.bottom_left + Vec2(0.02, 0.06), scale=1.1, color=color.white)
crosshair = Text('+', origin=(0, 0), scale=2, color=color.white, position=(0, 0))

robbing_bar = Entity(parent=camera.ui, model='quad', color=color.black66, scale=(0.4, 0.05), enabled=False)
robbing_fill = Entity(parent=robbing_bar, model='quad', color=color.gold, scale=(0, 1), origin=(-0.5, 0))
robbing_txt = Text('Грабим...', parent=robbing_bar, origin=(0, 0), y=0.06, scale=1.2, enabled=False)


def update_hud():
    global money, health, wanted, current_gun, ammo, broom, buckwheat, condensed
    money_txt.text = f'Деньги: ${money} | 🧹{broom} 🥣{buckwheat} 🥫{condensed}'
    health_txt.text = f'Здоровье: {max(0, int(health))}'
    wanted_txt.text = '★' * wanted if wanted else ''
    name, dmg, _ = GUNS[current_gun]
    gun_txt.text = f'{name}  ({ammo[current_gun]})'


update_hud()

# --------------------------------------------------------------------------- мир
Entity(model='plane', scale=WORLD * 2.2, collider='box', color=color.rgb32(96, 168, 74), texture='grass')

buildings = []       # (x, z, hx, hz) для простой коллизии
road_tiles = []


def add_road(x, z, horizontal):
    e = Entity(model='cube', position=(x, 0.01, z),
               scale=(WORLD * 2, 0.02, ROAD_W) if horizontal else (ROAD_W, 0.02, WORLD * 2),
               color=color.rgb32(52, 52, 58))
    road_tiles.append(e)


for i in (-45, 0, 45):
    add_road(i, 0, False)
    add_road(0, i, True)


def add_building(x, z, sx, sz, h, c):
    Entity(model='cube', position=(x, h / 2, z), scale=(sx, h, sz), color=c, collider='box')
    buildings.append((x, z, sx / 2, sz / 2))


def district_sign(x, z, label, col):
    e = Entity(model='cube', position=(x, 4, z), scale=(4, 1.2, 0.3), color=col)
    t = Text(label, parent=e, scale=12, origin=(0, 0), z=-0.6, color=color.white)
    t.billboard = True
    return e


# кварталы: обычные дома
for gx in (-70, -60, 60, 70):
    for gz in (-70, -25, 25, 70):
        add_building(gx + random.uniform(-4, 4), gz + random.uniform(-4, 4),
                     random.uniform(8, 14), random.uniform(8, 14),
                     random.uniform(8, 24),
                     color.rgb32(random.randint(120, 220), random.randint(120, 200), random.randint(120, 200)))

# ограбляемые точки: (позиция, награда, тип, вывеска, перезарядка)
SHOPS = [
    (Vec3(6.5, 0, -30),  500,  'Магазин',    color.rgb32(70, 130, 220), 20),
    (Vec3(-6.5, 0, 30),  500,  'Магазин',    color.rgb32(70, 130, 220), 20),
    (Vec3(30, 0, 6.5),  1500,  'Ювелирка',   color.rgb32(200, 170, 40), 45),
    (Vec3(-30, 0, -6.5), 1500, 'Ювелирка',   color.rgb32(200, 170, 40), 45),
]
for pos, reward, label, col, cd in SHOPS:
    s = 5 if label == 'Магазин' else 6
    horiz = abs(pos.x) > abs(pos.z)
    add_building(pos.x, pos.z, s if horiz else 10, 10 if horiz else s, 6, col)
    if horiz:
        district_sign(pos.x + s / 2 + 0.6, pos.z, label, col)
    else:
        district_sign(pos.x, pos.z + s / 2 + 0.6, label, col)
shop_cooldown = [0.0] * len(SHOPS)

# оружейка — покупка патронов за деньги
GUN_SHOP = Vec3(6.5, 0, 30)
add_building(GUN_SHOP.x, GUN_SHOP.z, 5, 10, 6, color.rgb32(40, 40, 48))
district_sign(GUN_SHOP.x, GUN_SHOP.z, 'ОРУЖЕЙКА', color.rgb32(150, 40, 40))

# гречневый завод — мама дерётся за гречку
FACTORY = Vec3(-45, 0, 45)
add_building(FACTORY.x, FACTORY.z, 26, 14, 9, color.rgb32(138, 111, 82))
Entity(model='cube', position=(FACTORY.x - 8, 8, FACTORY.z - 4), scale=(4, 16, 4), color=color.rgb32(122, 95, 66))
Entity(model='cube', position=(FACTORY.x - 2, 6.5, FACTORY.z - 4), scale=(4, 13, 4), color=color.rgb32(122, 95, 66))
district_sign(FACTORY.x, FACTORY.z + 8, 'ГРЕЧНЕВЫЙ ЗАВОД', color.rgb32(255, 216, 61))


def make_mom(dress):
    mom = Entity(position=FACTORY + Vec3(10, 0, 10))
    Entity(parent=mom, model='cube', position=(0, 0.95, 0), scale=(1.1, 1.2, 0.7), color=dress)
    Entity(parent=mom, model='cube', position=(0, 1.95, 0), scale=(0.7, 0.7, 0.65), color=color.rgb32(250, 150, 180))
    Entity(parent=mom, model='cube', position=(0, 1.9, 0.4), scale=(0.3, 0.22, 0.3), color=color.rgb32(255, 120, 150))
    Entity(parent=mom, model='cube', position=(0.75, 1.15, 0), scale=(0.2, 0.7, 0.2), color=color.rgb32(250, 150, 180))
    Entity(parent=mom, model='cube', position=(-0.75, 1.15, 0), scale=(0.2, 0.7, 0.2), color=color.rgb32(250, 150, 180))
    return mom


MOM = make_mom(color.rgb32(194, 59, 176))
RIVAL = make_mom(color.rgb32(43, 176, 160))
RIVAL.position = FACTORY + Vec3(14, 0, 13)

# --------------------------------------------------------------------------- машинки
CARS = []


def make_car(pos, body_col, name, fast=False):
    car = Entity(position=pos, name=name)
    Entity(parent=car, model='cube', position=(0, 0.55, 0), scale=(2.2, 0.7, 4.6), color=body_col, collider='box')
    Entity(parent=car, model='cube', position=(0, 1.1, -0.3), scale=(1.8, 0.55, 2.2), color=color.rgb32(30, 40, 60))
    for wx in (-0.95, 0.95):
        for wz in (-1.5, 1.5):
            Entity(parent=car, model='cube', position=(wx, 0.25, wz), scale=(0.3, 0.5, 0.9), color=color.rgb32(20, 20, 20))
    Entity(parent=car, model='cube', position=(0, 0.6, 2.32), scale=(1.8, 0.25, 0.1), color=color.rgb32(255, 240, 150))
    car.speed = 0
    car.max_speed = 34 if fast else 18
    CARS.append(car)
    return car


make_car(Vec3(8, 0, 8), color.rgb32(230, 190, 30), 'Такси')
make_car(Vec3(-8, 0, -8), color.rgb32(60, 160, 220), 'Седан')
LAMBO = make_car(Vec3(3, 0, -60), color.rgb32(220, 170, 20), 'Lamborghini', fast=True)
Entity(model='cube', position=(3, 2.2, -60), scale=(2.4, 0.06, 5), color=color.rgb32(255, 230, 90))

driving = None       # машина, в которой сидим


def world_blocked(p):
    if abs(p.x) > WORLD or abs(p.z) > WORLD:
        return True
    for x, z, hx, hz in buildings:
        if abs(p.x - x) < hx + 0.6 and abs(p.z - z) < hz + 0.6:
            return True
    return False


# --------------------------------------------------------------------------- персонажи
def make_peppa(parent):
    Entity(parent=parent, model='cube', position=(0, 0.9, 0), scale=(0.9, 1.0, 0.6), color=color.rgb32(225, 60, 70))
    Entity(parent=parent, model='cube', position=(0, 1.75, 0.05), scale=(0.75, 0.75, 0.6), color=color.rgb32(250, 150, 180))
    Entity(parent=parent, model='cube', position=(0, 1.7, 0.42), scale=(0.3, 0.25, 0.35), color=color.rgb32(255, 120, 150))
    Entity(parent=parent, model='cube', position=(0.28, 1.15, 0.05), scale=(0.35, 0.5, 0.1), color=color.rgb32(250, 150, 180))
    Entity(parent=parent, model='cube', position=(-0.28, 1.15, 0.05), scale=(0.35, 0.5, 0.1), color=color.rgb32(250, 150, 180))
    Entity(parent=parent, model='cube', position=(0, 0.25, 0), scale=(0.6, 0.5, 0.5), color=color.rgb32(250, 150, 180))


player = Entity(position=Vec3(0, 0, 10))
make_peppa(player)
player.speed = 10
camera.fov = 95
mouse.locked = True
mouse.visible = False

GUNS_VIEW = [
    Entity(parent=camera, model='cube', position=(0.55, -0.4, 1.2), scale=(0.12, 0.2, 0.6), color=color.rgb32(60, 60, 70), enabled=True),
    Entity(parent=camera, model='cube', position=(0.55, -0.4, 1.2), scale=(0.16, 0.22, 1.0), color=color.rgb32(80, 50, 30), enabled=False),
    Entity(parent=camera, model='cube', position=(0.55, -0.45, 1.2), scale=(0.3, 0.35, 1.1), color=color.rgb32(50, 90, 50), enabled=False),
]

cops = []
cop_timer = 0.0


class Buba(Entity):
    def __init__(self, pos):
        super().__init__(position=pos)
        Entity(parent=self, model='cube', position=(0, 0.9, 0), scale=(1.0, 1.1, 0.7), color=color.rgb32(70, 110, 220), collider='box')
        Entity(parent=self, model='cube', position=(0, 1.85, 0), scale=(0.8, 0.8, 0.7), color=color.rgb32(90, 130, 235))
        Entity(parent=self, model='cube', position=(0.3, 2.1, 0.05), scale=(0.25, 0.4, 0.25), color=color.rgb32(90, 130, 235))
        Entity(parent=self, model='cube', position=(-0.3, 2.1, 0.05), scale=(0.25, 0.4, 0.25), color=color.rgb32(90, 130, 235))
        Entity(parent=self, model='cube', position=(0, 1.9, 0.36), scale=(0.5, 0.12, 0.05), color=color.white)
        Entity(parent=self, model='cube', position=(0.14, 1.9, 0.36), scale=(0.1, 0.12, 0.04), color=color.black)
        Entity(parent=self, model='cube', position=(-0.14, 1.9, 0.36), scale=(0.1, 0.12, 0.04), color=color.black)
        self.alive = True
        self.hp = 100
        self.respawn_t = 0

    def update(self):
        global health
        if not self.alive:
            self.respawn_t -= time.dt
            if self.respawn_t <= 0:
                self.alive = True
                self.hp = 100
                self.position = Vec3(random.uniform(-80, 80), 0, random.uniform(-80, 80))
            return
        if self.y < 0:
            self.y = 0
        to_p = player.position - self.position
        d = to_p.length()
        if d < 25 and d > 1.2:
            self.position += to_p.normalized() * 6 * time.dt
            self.look_at(player.position + Vec3(0, 1, 0))
        elif d <= 1.2:
            health -= 12 * time.dt
            update_hud()
        self.position = Vec3(self.position.x, 0, self.position.z)


BUBA = Buba(Vec3(-20, 0, 40))


def make_cop(pos):
    cop = Entity(position=pos)
    Entity(parent=cop, model='cube', position=(0, 0.9, 0), scale=(0.8, 1.0, 0.5), color=color.rgb32(40, 60, 190), collider='box')
    Entity(parent=cop, model='cube', position=(0, 1.7, 0), scale=(0.6, 0.6, 0.55), color=color.rgb32(240, 190, 150))
    Entity(parent=cop, model='cube', position=(0, 2.05, 0), scale=(0.7, 0.15, 0.6), color=color.rgb32(30, 40, 120))
    cop.alive = True
    cop.hp = 60
    cops.append(cop)
    return cop


# --------------------------------------------------------------------------- стрельба
shoot_cd = 0.0
tracers = []


def shoot():
    global ammo, money, current_gun
    if driving or ammo[current_gun] <= 0:
        return
    ammo[current_gun] -= 1
    update_hud()
    name, dmg, _ = GUNS[current_gun]
    origin = camera.world_position
    shots = 5 if name == 'Дробовик' else 1
    for _ in range(shots):
        direction = camera.forward + Vec3(random.uniform(-0.03, 0.03), random.uniform(-0.02, 0.02), 0) * (5 if shots > 1 else 1)
        hit = raycast(origin, direction.normalized(), distance=120, ignore=(player,))
        end = hit.world_point if hit.hit else origin + direction.normalized() * 120
        tr = Entity(model='cube', scale=(0.05, 0.05, distance(origin, end)), color=color.yellow, position=origin)
        tr.look_at(end)
        tracers.append([tr, 0.06])
        if not hit.hit:
            continue
        target = hit.entity.parent if hit.entity.parent in cops or hit.entity.parent == BUBA else hit.entity
        if isinstance(target, Buba) and target.alive:
            target.hp -= dmg
            if target.hp <= 0:
                target.alive = False
                target.y = -50
                target.respawn_t = 20
                money += 250
                condensed += 1
                toast('Буба побеждён! +250$ и сгущёнка (Спущенка)')
                update_hud()
        elif target in cops and target.alive:
            target.hp -= dmg
            if target.hp <= 0:
                destroy(target)
                cops.remove(target)
                money += 100
                update_hud()
    if current_gun == 2:      # RPG — взрыв по площади
        boom = Entity(model='sphere', color=color.orange, scale=1)
        boom.position = camera.world_position + camera.forward * 2
        boom.animate_scale(8, duration=0.4)
        destroy(boom, delay=0.4)
        for c in list(cops):
            if distance(c.position, player.position) < 12:
                destroy(c)
                cops.remove(c)
                money += 100
        if BUBA.alive and distance(Vec3(BUBA.position.x, 0, BUBA.position.z), player.position) < 12:
            BUBA.alive = False
            BUBA.y = -50
            BUBA.respawn_t = 20
            money += 250
            condensed += 1
            toast('Буба побеждён! +250$ и сгущёнка (Спущенка)')
        update_hud()


# --------------------------------------------------------------------------- ввод
def input(key):
    global driving, current_gun, wanted, money, ammo
    if key == 'escape':
        mouse.locked = not mouse.locked
        mouse.visible = not mouse.locked
    if mouse.locked:
        if key == '1':
            current_gun = 0
        elif key == '2':
            current_gun = 1
        elif key == '3':
            current_gun = 2
        elif key == 'left mouse down':
            shoot()
        elif key == 'e':
            if driving:
                player.position = driving.position + driving.right * 2.5
                driving.speed = 0
                driving = None
            else:
                for car in CARS:
                    if distance(player.position, car.position) < 3.5:
                        driving = car
                        break
        elif key == 'r' and not driving:
            try_rob()
        elif key == 'f':
            buy_ammo()
        elif key == 'g':
            eat_food()
        elif key == 'b':
            bribe_cops()
        elif key == 'x':
            start_fight()


try_robbing = None     # (индекс магазина, таймер)


def try_rob():
    global try_robbing
    for i, (pos, reward, label, col, cd) in enumerate(SHOPS):
        if shop_cooldown[i] <= 0 and distance(player.position, pos) < 9:
            try_robbing = [i, 0.0]
            robbing_bar.enabled = True
            robbing_txt.enabled = True
            robbing_txt.text = f'Грабим {label.lower()}...'
            return


def near_hint():
    global driving
    if driving:
        return f'E — выйти из машины ({driving.name})'
    for i, (pos, reward, label, col, cd) in enumerate(SHOPS):
        if shop_cooldown[i] <= 0 and distance(player.position, pos) < 9:
            return f'R — ограбить {label.lower()} (+${reward})'
    if distance(player.position, GUN_SHOP) < 8 and money >= 100:
        return 'F — купить патроны ($100)'
    if fight_cd <= 0 and distance(player.position, FACTORY) < 22:
        return 'X — смотреть, как мама дерётся за гречку!'
    for car in CARS:
        if distance(player.position, car.position) < 3.5:
            return f'E — сесть в {car.name}'
    return 'G — поесть | B — взятка метлами | X — драка мамы на заводе'


def buy_ammo():
    global money, ammo
    if distance(player.position, GUN_SHOP) < 8 and money >= 100:
        money -= 100
        ammo = [ammo[0] + 12, ammo[1] + 6, ammo[2] + 2]
        update_hud()


def toast(msg):
    t = Text(msg, origin=(0, 0), position=(0, 0.15), scale=1.3, color=color.yellow, background=True)
    destroy(t, delay=2.6)


def eat_food():
    global condensed, buckwheat, health
    if condensed > 0:
        condensed -= 1
        health = min(100, health + 50)
        toast('Сгущёнка (Спущенка) съедена! +50 HP')
    elif buckwheat > 0:
        buckwheat -= 1
        health = min(100, health + 30)
        toast('Гречка съедена! +30 HP')
    else:
        toast('Нет еды! Выиграй драку на заводе или победи Бубу')
        return
    update_hud()


def bribe_cops():
    global broom, wanted
    if wanted > 0 and broom >= 2:
        broom -= 2
        wanted -= 1
        toast('Дворники приняли взятку: ★-1')
        update_hud()
    else:
        toast('Нужно 2 метлы для взятки' if wanted else 'Ты не в розыске')


def start_fight():
    global fight, fight_cd
    if fight_cd <= 0 and distance(player.position, FACTORY) < 22:
        fight = {'t': 0}
        fight_cd = 30
        toast('Мама дерётся за гречку! ⚔')


# --------------------------------------------------------------------------- главный цикл
def update():
    global shoot_cd, cop_timer, try_robbing, health, wanted, driving
    global fight, fight_cd, broom, buckwheat, condensed, salary_t

    # перезарядка магазинов
    for i in range(len(shop_cooldown)):
        if shop_cooldown[i] > 0:
            shop_cooldown[i] -= time.dt

    # зарплата метлами
    salary_t -= time.dt
    if salary_t <= 0:
        salary_t = 60
        broom += 2
        toast('Зарплата на заводе: +2 метлы 🧹')
        update_hud()

    # драка мамы за гречку
    if fight_cd > 0:
        fight_cd -= time.dt
    if fight:
        fight['t'] += time.dt
        t = fight['t']
        mid = FACTORY + Vec3(12, 0, 11.5)
        orbit = t * 6
        MOM.position = mid + Vec3(math.cos(orbit) * 2.2, abs(math.sin(t * 9)) * 0.4, math.sin(orbit) * 2.2)
        RIVAL.position = mid + Vec3(-math.cos(orbit) * 2.2, abs(math.cos(t * 9)) * 0.4, -math.sin(orbit) * 2.2)
        MOM.look_at(RIVAL.position + Vec3(0, 1, 0))
        RIVAL.look_at(MOM.position + Vec3(0, 1, 0))
        if t >= 5:
            fight = None
            if random.random() < 0.75:
                buckwheat += 1
                condensed += 1
                broom += 1
                toast('🏆 Мама победила! Трофеи: гречка, сгущёнка (Спущенка) и метла')
            else:
                toast('💔 Мама проиграла... Гречка досталась соседке')
            update_hud()

    # трассеры
    for t in tracers[:]:
        t[1] -= time.dt
        if t[1] <= 0:
            destroy(t[0])
            tracers.remove(t)

    hint_txt.text = near_hint()

    # ---- движение игрока / машины
    if driving:
        car = driving
        car.speed += (held_keys['w'] - held_keys['s']) * 30 * time.dt
        car.speed = clamp(car.speed, -8, car.max_speed)
        car.speed *= (1 - 0.4 * time.dt) if not held_keys['w'] and not held_keys['s'] else 1
        steer = (held_keys['d'] - held_keys['a']) * 90 * time.dt * clamp(abs(car.speed) / 10, 0, 1)
        car.rotation_y += steer
        move = car.forward * car.speed * time.dt
        new_pos = car.position + move
        if not world_blocked(new_pos):
            car.position = new_pos
        player.position = car.position
        camera.position = car.world_position - car.forward * 13 + Vec3(0, 7, 0)
        camera.rotation = car.rotation
        camera.rotation_x = 18
        update_hud()
        return

    player.rotation_y += mouse.velocity[0] * 60
    speed = player.speed * (1.8 if held_keys['shift'] else 1)
    direction = Vec3(held_keys['d'] - held_keys['a'], 0, held_keys['w'] - held_keys['s']).normalized()
    if direction.length() > 0:
        move = direction.rotated(Vec3(0, player.rotation_y, 0)) * speed * time.dt
        step = player.position + move
        if not world_blocked(Vec3(step.x, player.position.y, player.position.z)):
            player.position = Vec3(step.x, player.position.y, player.position.z)
        if not world_blocked(Vec3(player.position.x, player.position.y, step.z)):
            player.position = Vec3(player.position.x, player.position.y, step.z)
        player.rotation_z = math.sin(time.time() * 10) * 4      # вперевалку
    else:
        player.rotation_z = 0

    camera.position = player.world_position - player.forward * 8 + Vec3(0, 5, 0)
    camera.rotation = player.rotation
    camera.rotation_x = 15

    # ---- грабёж
    if try_robbing:
        idx, t = try_robbing
        if held_keys['r'] and distance(player.position, SHOPS[idx][0]) < 10:
            t += time.dt
            robbing_fill.scale_x = min(1, t / 3)
            if t >= 3:
                pos, reward, label, col, cd = SHOPS[idx]
                money += reward
                wanted = min(5, wanted + 1)
                shop_cooldown[idx] = cd
                try_robbing = None
                robbing_bar.enabled = False
                robbing_txt.enabled = False
                update_hud()
        else:
            try_robbing = None
            robbing_bar.enabled = False
            robbing_txt.enabled = False

    # ---- стрельба (автоогонь при зажатии)
    shoot_cd -= time.dt
    if held_keys['left mouse'] and shoot_cd <= 0 and mouse.locked:
        shoot()
        shoot_cd = GUNS[current_gun][2]

    # ---- полиция
    if wanted > 0:
        cop_timer -= time.dt
        if cop_timer <= 0 and len(cops) < wanted * 2:
            make_cop(player.position + Vec3(random.uniform(-40, 40), 0, random.uniform(-40, 40)))
            cop_timer = 3
    for c in cops[:]:
        if not c.alive:
            continue
        to_p = player.position - c.position
        if to_p.length() > 1.5:
            c.position += to_p.normalized() * 7 * time.dt
            c.look_at(player.position + Vec3(0, 1, 0))
        else:
            health -= 15 * time.dt
    if health <= 0:
        print('Пеппу поймала полиция! Игра окончена.')
        application.quit()

    update_hud()


intro = Text(
    'ПЕППА-СИТИ 3D\n'
    'WASD — ходьба, Shift — бег, мышь — камера\n'
    'E — сесть в машину (найди Lamborghini!), R — ограбить магазин или ювелирку\n'
    '1/2/3 — пистолет, дробовик, RPG, ЛКМ — стрелять, F — купить патроны у оружейки\n'
    'X — драка мамы за гречку на заводе, G — поесть, B — взятка метлами (2 шт = −1 звезда)\n'
    'Зарплата приходит метлами! Остерегайся Бубы и полиции!',
    origin=(0, 0), scale=1.1, color=color.white, background=True, enabled=True)


def hide_intro():
    intro.enabled = False


invoke(hide_intro, delay=8)

app.run()
