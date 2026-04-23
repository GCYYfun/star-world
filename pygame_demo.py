"""pygame_demo.py — star_world ECS × pygame 太空射击演示

操作：WASD/方向键移动，自动射击，ESC退出
"""

import math, random
from dataclasses import dataclass, field
import pygame
from star_world import (
    App,
    Component,
    Context,
    CoreModule,
    EventQueue,
    GameConfig,
    Query,
    RenderBuffer,
    Scene,
    SceneRequest,
    SingletonComponent,
    System,
    Time,
    World,
)
from star_world.backends.pygame import (
    KeyDownEvent,
    KeyUpEvent,
    MouseMotionEvent,
    MouseButtonDownEvent,
    PygameModule,
    QuitEvent,
)


# ── Render Commands ──────────────────────────────────────────────────
class FillCmd:
    def __init__(self, c):
        self.c = c

    def execute(self, s):
        s.fill(self.c)


class CircleCmd:
    def __init__(self, color, pos, r, w=0):
        self.color, self.pos, self.r, self.w = color, pos, r, w

    def execute(self, s):
        pygame.draw.circle(
            s, self.color, (int(self.pos[0]), int(self.pos[1])), max(1, self.r), self.w
        )


class GlowCmd:
    def __init__(self, color, pos, r, glow=10):
        self.color, self.pos, self.r, self.glow = color, pos, r, glow

    def execute(self, s):
        cx, cy = int(self.pos[0]), int(self.pos[1])
        r = max(1, self.r)
        g = self.glow
        surf = pygame.Surface((r * 2 + g * 4, r * 2 + g * 4), pygame.SRCALPHA)
        c2 = (r + g * 2, r + g * 2)
        for i in range(g, 0, -1):
            pygame.draw.circle(surf, (*self.color, int(60 * (1 - i / g))), c2, r + i)
        pygame.draw.circle(surf, (*self.color, 230), c2, r)
        s.blit(surf, (cx - r - g * 2, cy - r - g * 2))


class PolyCmd:
    def __init__(self, color, pts, w=0):
        self.color, self.pts, self.w = color, pts, w

    def execute(self, s):
        len(self.pts) >= 3 and pygame.draw.polygon(s, self.color, self.pts, self.w)


class TextCmd:
    def __init__(self, txt, font, color, pos, center=True):
        self.txt, self.font, self.color, self.pos, self.center = (
            txt,
            font,
            color,
            pos,
            center,
        )

    def execute(self, s):
        surf = self.font.render(self.txt, True, self.color)
        r = (
            surf.get_rect(center=self.pos)
            if self.center
            else surf.get_rect(topleft=self.pos)
        )
        s.blit(surf, r)


class BarCmd:
    def __init__(self, x, y, cur, mx, w=44):
        self.x, self.y, self.cur, self.mx, self.w = x, y, cur, mx, w

    def execute(self, s):
        ratio = max(0, self.cur / self.mx)
        bx, by = int(self.x - self.w // 2), int(self.y)
        pygame.draw.rect(s, (50, 15, 15), (bx, by, self.w, 5), border_radius=2)
        fw = int(self.w * ratio)
        if fw > 0:
            pygame.draw.rect(
                s,
                (int(255 * (1 - ratio)), int(255 * ratio), 0),
                (bx, by, fw, 5),
                border_radius=2,
            )


class StarBgCmd:
    def __init__(self, stars):
        self.stars = stars

    def execute(self, s):
        for x, y, b, sz in self.stars:
            c = int(b * 255)
            pygame.draw.circle(s, (c, c, min(255, c + 40)), (int(x), int(y)), sz)


# ── Components ───────────────────────────────────────────────────────
@dataclass
class Pos(Component):
    x: float = 0.0
    y: float = 0.0


@dataclass
class Vel(Component):
    vx: float = 0.0
    vy: float = 0.0


@dataclass
class Hp(Component):
    cur: int = 100
    mx: int = 100

    @property
    def dead(self):
        return self.cur <= 0


@dataclass
class PlayerTag(Component):
    spd: float = 220.0
    cd: float = 0.0
    ang: float = -90.0


@dataclass
class EnemyTag(Component):
    name: str = ""
    score: int = 10
    spd: float = 55.0
    ang: float = 0.0


@dataclass
class BulletTag(Component):
    dmg: int = 25
    life: float = 1.8


@dataclass
class Dead(Component):
    pass


@dataclass
class Particle(Component):
    life: float = 0.9
    mx: float = 0.9
    color: tuple = (255, 200, 50)
    r: float = 3.0


# ── Singletons ───────────────────────────────────────────────────────
@dataclass
class Keys(SingletonComponent):
    held: set = field(default_factory=set)


@dataclass
class Mouse(SingletonComponent):
    x: float = 0.0
    y: float = 0.0
    clicked: bool = False


@dataclass
class Score(SingletonComponent):
    val: int = 0
    wave: int = 1
    hp_mul: float = 1.0


@dataclass
class StarField(SingletonComponent):
    data: list = field(default_factory=list)


@dataclass
class Fonts(SingletonComponent):
    big: object = None
    med: object = None
    sm: object = None


# ── Events ───────────────────────────────────────────────────────────
@dataclass
class DmgEv:
    target: int
    amt: int


@dataclass
class ExplEv:
    x: float
    y: float
    color: tuple
    n: int = 10


@dataclass
class PlayerDeadEv:
    pass


@dataclass
class WaveClearEv:
    pass


# ── Systems ──────────────────────────────────────────────────────────
class InputSys(System):
    query = Query().ro_singleton(EventQueue).rw_singleton(Keys, Mouse)
    priority = 1

    def update(self, ctx):
        eq = ctx.singleton(EventQueue)
        k = ctx.singleton_rw(Keys)
        m = ctx.singleton_rw(Mouse)
        m.clicked = False
        for e in eq.drain_type(KeyDownEvent):
            k.held.add(e.key)
        for e in eq.drain_type(KeyUpEvent):
            k.held.discard(e.key)
        for e in eq.drain_type(MouseMotionEvent):
            m.x = e.x
            m.y = e.y
        for e in eq.drain_type(MouseButtonDownEvent):
            if e.button == 1:
                m.clicked = True
                m.x = e.x
                m.y = e.y


class PlayerMoveSys(System):
    query = Query().rw(Pos, Vel, PlayerTag).ro_singleton(Keys, Time).exclude(Dead)
    priority = 10

    def update(self, ctx):
        import pygame as pg

        k = ctx.singleton(Keys)
        dt = ctx.singleton(Time).delta_scaled
        dx = dy = 0
        if pg.K_LEFT in k.held or pg.K_a in k.held:
            dx -= 1
        if pg.K_RIGHT in k.held or pg.K_d in k.held:
            dx += 1
        if pg.K_UP in k.held or pg.K_w in k.held:
            dy -= 1
        if pg.K_DOWN in k.held or pg.K_s in k.held:
            dy += 1
        for _, (pos, vel, p) in ctx.iter(Pos, Vel, PlayerTag):
            dist = (dx * dx + dy * dy) ** 0.5 or 1
            vel.vx = dx / dist * p.spd if (dx or dy) else 0
            vel.vy = dy / dist * p.spd if (dx or dy) else 0
            if dx or dy:
                p.ang = math.degrees(math.atan2(dy, dx))
            p.cd = max(0, p.cd - dt)


class AiSys(System):
    query = Query().ro(Pos, EnemyTag).rw(Vel).ro_singleton(Time).exclude(Dead)
    priority = 11

    def update(self, ctx):
        dt = ctx.singleton(Time).delta_scaled
        pp = next(
            (
                (pos.x, pos.y)
                for e, (pos,) in ctx.iter(Pos)
                if ctx.get(e, PlayerTag) and not ctx.get(e, Dead)
            ),
            None,
        )
        if not pp:
            return
        for _, (pos, en, vel) in ctx.iter(Pos, EnemyTag, Vel):
            dx, dy = pp[0] - pos.x, pp[1] - pos.y
            d = (dx * dx + dy * dy) ** 0.5 or 1
            vel.vx = dx / d * en.spd
            vel.vy = dy / d * en.spd
            en.ang = (en.ang + 60 * dt) % 360


class MoveSys(System):
    query = Query().rw(Pos).ro(Vel).ro_singleton(Time, GameConfig).exclude(Dead)
    priority = 20

    def update(self, ctx):
        dt = ctx.singleton(Time).delta_scaled
        cfg = ctx.singleton(GameConfig)
        for _, (pos, vel) in ctx.iter(Pos, Vel):
            pos.x = max(0, min(cfg.width, pos.x + vel.vx * dt))
            pos.y = max(0, min(cfg.height, pos.y + vel.vy * dt))


class BulletMoveSys(System):
    query = Query().rw(Pos, BulletTag).ro(Vel).ro_singleton(Time).exclude(Dead)
    priority = 21

    def update(self, ctx):
        dt = ctx.singleton(Time).delta_scaled
        for e, (pos, b, vel) in ctx.iter(Pos, BulletTag, Vel):
            pos.x += vel.vx * dt
            pos.y += vel.vy * dt
            b.life -= dt
            if b.life <= 0:
                ctx.despawn(e)


class ShootSys(System):
    query = Query().ro(Pos, PlayerTag).ro_singleton(Time, EventQueue).exclude(Dead)
    priority = 15

    def __init__(self, scene=None):
        self.scene = scene

    def update(self, ctx):
        dt = ctx.singleton(Time).delta_scaled
        enemies = [
            (e, pos)
            for e, (pos,) in ctx.iter(Pos)
            if ctx.get(e, EnemyTag) and not ctx.get(e, Dead)
        ]
        for pe, (ppos, p) in ctx.iter(Pos, PlayerTag):
            p.cd = max(0, p.cd - dt)
            if p.cd > 0 or not enemies:
                continue
            ne, npos = min(
                enemies,
                key=lambda ep: (
                    ((ep[1].x - ppos.x) ** 2 + (ep[1].y - ppos.y) ** 2) ** 0.5
                ),
            )
            dx, dy = npos.x - ppos.x, npos.y - ppos.y
            d = (dx * dx + dy * dy) ** 0.5 or 1
            spd = 320
            e = (
                ctx.spawn()
                .with_(
                    Pos(ppos.x, ppos.y), Vel(dx / d * spd, dy / d * spd), BulletTag()
                )
                .build()
            )
            if self.scene:
                self.scene.track(e)
            p.cd = 0.22


class HitSys(System):
    query = Query().ro(Pos, BulletTag).ro_singleton(EventQueue).exclude(Dead)
    priority = 30
    HIT = 18

    def update(self, ctx):
        enemies = [
            (e, pos)
            for e, (pos,) in ctx.iter(Pos)
            if ctx.get(e, EnemyTag) and not ctx.get(e, Dead)
        ]
        to_del = []
        for be, (bpos, b) in ctx.iter(Pos, BulletTag):
            for ee, epos in enemies:
                if ((bpos.x - epos.x) ** 2 + (bpos.y - epos.y) ** 2) ** 0.5 < self.HIT:
                    ctx.emit(DmgEv(ee, b.dmg))
                    to_del.append(be)
                    break
        for e in to_del:
            ctx.despawn(e)


class PlayerHitSys(System):
    query = Query().ro(Pos, PlayerTag, EnemyTag).ro_singleton(EventQueue).exclude(Dead)
    priority = 31

    def update(self, ctx):
        players = [
            (e, pos)
            for e, (pos,) in ctx.iter(Pos)
            if ctx.get(e, PlayerTag) and not ctx.get(e, Dead)
        ]
        enemies = [
            (e, pos)
            for e, (pos,) in ctx.iter(Pos)
            if ctx.get(e, EnemyTag) and not ctx.get(e, Dead)
        ]

        HIT_DIST = 26
        for pe, ppos in players:
            for ee, epos in enemies:
                if ((ppos.x - epos.x) ** 2 + (ppos.y - epos.y) ** 2) ** 0.5 < HIT_DIST:
                    ctx.emit(DmgEv(pe, 15))
                    ctx.emit(DmgEv(ee, 200))


class DmgSys(System):
    query = Query().rw(Hp).ro_singleton(EventQueue).exclude(Dead)
    priority = 40

    def update(self, ctx):
        for ev in ctx.singleton(EventQueue).drain_type(DmgEv):
            hp = ctx.get(ev.target, Hp)
            if hp:
                hp.cur = max(0, hp.cur - ev.amt)


class DeathSys(System):
    query = Query().ro(Hp).ro_singleton(EventQueue)
    priority = 50

    def update(self, ctx):
        for e, (hp,) in ctx.iter(Hp):
            if hp.dead and not ctx.get(e, Dead):
                ctx._world.add_component(e, Dead())
                pos = ctx.get(e, Pos)
                if pos:
                    col = (255, 80, 20) if ctx.get(e, EnemyTag) else (80, 160, 255)
                    ctx.emit(ExplEv(pos.x, pos.y, col, 14))
                    if ctx.get(e, EnemyTag):
                        ctx.emit(DmgEv(e, 0))
                    if ctx.get(e, PlayerTag):
                        ctx.emit(PlayerDeadEv())


class ScoreSys(System):
    query = Query().ro_singleton(EventQueue).rw_singleton(Score)
    priority = 55
    _had_enemies = False

    def update(self, ctx):
        sc = ctx.singleton_rw(Score)
        enemies_total = [e for e, _ in ctx.iter(Pos) if ctx.get(e, EnemyTag)]
        alive = [e for e in enemies_total if not ctx.get(e, Dead)]
        if enemies_total:
            self._had_enemies = True
        for ev in ctx.singleton(EventQueue).drain_type(DmgEv):
            if ev.amt == 0:
                en = ctx.get(ev.target, EnemyTag)
                if en:
                    sc.val += en.score
        if self._had_enemies and not alive:
            self._had_enemies = False
            ctx.emit(WaveClearEv())


class WaveSys(System):
    query = (
        Query().ro_singleton(EventQueue, GameConfig).rw_singleton(Score, SceneRequest)
    )
    priority = 60

    def update(self, ctx):
        if ctx.singleton(EventQueue).drain_type(PlayerDeadEv):
            req = ctx.singleton_rw(SceneRequest)
            req.action = "switch"
            req.scene_id = "gameover"
        if ctx.singleton(EventQueue).drain_type(WaveClearEv):
            sc = ctx.singleton_rw(Score)
            sc.wave += 1
            sc.hp_mul *= 1.3
            # 直接在当前 World 中追加新波次敌人（不切换场景）
            ctx.emit(_SpawnWaveEv())


class ParticleSys(System):
    query = Query().rw(Particle, Pos, Vel).ro_singleton(Time, EventQueue).exclude(Dead)
    priority = 35

    def __init__(self, scene=None):
        self.scene = scene

    def update(self, ctx):
        dt = ctx.singleton(Time).delta_scaled
        for e, (par, pos, vel) in ctx.iter(Particle, Pos, Vel):
            par.life -= dt
            pos.x += vel.vx * dt
            pos.y += vel.vy * dt
            vel.vx *= 0.92
            vel.vy *= 0.92
            if par.life <= 0:
                ctx.despawn(e)
        for ev in ctx.singleton(EventQueue).drain_type(ExplEv):
            for _ in range(ev.n):
                ang = random.uniform(0, math.pi * 2)
                spd = random.uniform(60, 200)
                e = (
                    ctx.spawn()
                    .with_(
                        Pos(ev.x, ev.y),
                        Vel(math.cos(ang) * spd, math.sin(ang) * spd),
                        Particle(
                            random.uniform(0.4, 1.0),
                            1.0,
                            ev.color,
                            random.uniform(2, 5),
                        ),
                    )
                    .build()
                )
                if self.scene:
                    self.scene.track(e)


# ── Render Systems ───────────────────────────────────────────────────
class BgRenderSys(System):
    query = Query().ro_singleton(RenderBuffer, StarField, GameConfig)
    priority = 800

    def update(self, ctx):
        cfg = ctx.singleton(GameConfig)
        buf = ctx.singleton_rw(RenderBuffer)
        buf.push(FillCmd((5, 5, 18)))
        sf = ctx.singleton(StarField)
        if not sf.data:
            sf.data = [
                (
                    random.uniform(0, cfg.width),
                    random.uniform(0, cfg.height),
                    random.uniform(0.1, 0.7),
                    random.randint(1, 2),
                )
                for _ in range(180)
            ]
        buf.push(StarBgCmd(sf.data))


class EntityRenderSys(System):
    query = Query().ro(Pos).ro_singleton(RenderBuffer, Time)
    priority = 810

    def update(self, ctx):
        buf = ctx.singleton_rw(RenderBuffer)
        t = ctx.singleton(Time)
        pulse = 0.15 * math.sin(t.elapsed_real * 4)
        for e, (pos,) in ctx.iter(Pos):
            if ctx.get(e, Dead):
                continue
            if ctx.get(e, PlayerTag):
                p = ctx.get(e, PlayerTag)
                ang = math.radians(p.ang)
                r, tip = 22, (pos.x + math.cos(ang) * 22, pos.y + math.sin(ang) * 22)
                l = (
                    pos.x + math.cos(ang + 2.4) * r * 0.8,
                    pos.y + math.sin(ang + 2.4) * r * 0.8,
                )
                ri = (
                    pos.x + math.cos(ang - 2.4) * r * 0.8,
                    pos.y + math.sin(ang - 2.4) * r * 0.8,
                )
                tail = (
                    pos.x + math.cos(ang + math.pi) * r * 0.5,
                    pos.y + math.sin(ang + math.pi) * r * 0.5,
                )
                buf.push(
                    GlowCmd((0, 200, 255), (pos.x, pos.y), int(r * (1 + pulse)), 12)
                )
                buf.push(PolyCmd((20, 180, 230), [tip, l, tail, ri]))
                buf.push(PolyCmd((180, 240, 255), [tip, l, tail, ri], 2))
            elif ctx.get(e, EnemyTag):
                en = ctx.get(e, EnemyTag)
                hp = ctx.get(e, Hp)
                n = 6
                ang0 = math.radians(en.ang)
                rad = 20
                pts = [
                    (
                        pos.x + math.cos(ang0 + i * math.pi * 2 / n) * rad,
                        pos.y + math.sin(ang0 + i * math.pi * 2 / n) * rad,
                    )
                    for i in range(n)
                ]
                buf.push(
                    GlowCmd(
                        (220, 40, 40), (pos.x, pos.y), int(rad * (1 + pulse * 0.5)), 10
                    )
                )
                buf.push(PolyCmd((180, 30, 30), pts))
                buf.push(PolyCmd((255, 80, 80), pts, 2))
                if hp:
                    buf.push(BarCmd(pos.x, pos.y - 30, hp.cur, hp.mx, 40))
            elif ctx.get(e, BulletTag):
                buf.push(GlowCmd((255, 230, 50), (pos.x, pos.y), 5, 8))
            elif ctx.get(e, Particle):
                par = ctx.get(e, Particle)
                ratio = par.life / par.mx
                r = max(1, int(par.r * ratio))
                buf.push(CircleCmd(par.color, (pos.x, pos.y), r))


class HUDRenderSys(System):
    query = Query().ro_singleton(RenderBuffer, Score, Time, Fonts, GameConfig)
    priority = 820

    def update(self, ctx):
        buf = ctx.singleton_rw(RenderBuffer)
        sc = ctx.singleton(Score)
        fonts = ctx.singleton(Fonts)
        cfg = ctx.singleton(GameConfig)
        if not fonts.med:
            fonts.big = pygame.font.SysFont("Arial", 52, bold=True)
            fonts.med = pygame.font.SysFont("Arial", 28, bold=True)
            fonts.sm = pygame.font.SysFont("Arial", 20)
        # Player HP bar
        hp = next(
            (
                ctx.get(e, Hp)
                for e, _ in ctx.iter(Pos)
                if ctx.get(e, PlayerTag) and not ctx.get(e, Dead)
            ),
            None,
        )
        if hp:
            bw, bh = 220, 18
            bx = cfg.width // 2 - bw // 2
            by = cfg.height - 36
            buf.push(CircleCmd((0, 150, 200), (cfg.width // 2, by + bh // 2), 6))
            buf.push(
                TextCmd(
                    f"♥  {hp.cur} / {hp.mx}",
                    fonts.sm,
                    (100, 220, 255),
                    (bx - 10, by + bh // 2),
                    False,
                )
            )
            pygame.draw.rect
        buf.push(TextCmd(f"SCORE  {sc.val:06d}", fonts.med, (0, 220, 255), (90, 28)))
        buf.push(
            TextCmd(f"WAVE  {sc.wave}", fonts.med, (255, 200, 0), (cfg.width - 90, 28))
        )


# ── Scenes ───────────────────────────────────────────────────────────
def _make_enemies(world, sc):
    wave_hp = int(sc.hp_mul * 100)
    cfg = [
        (f"α-{sc.wave}", 160, 140, wave_hp, 12, 55),
        (f"β-{sc.wave}", 380, 100, int(wave_hp * 1.2), 15, 48),
        (f"γ-{sc.wave}", 600, 130, int(wave_hp * 0.8), 10, 65),
        (f"δ-{sc.wave}", 820, 110, int(wave_hp * 1.5), 20, 42),
    ]
    return [
        world.spawn()
        .with_(Pos(x, y), Vel(0, 0), Hp(hp, hp), EnemyTag(name=n, score=s, spd=sp))
        .build()
        for n, x, y, hp, s, sp in cfg
    ]


@dataclass
class _SpawnWaveEv:
    pass


class SpawnWaveSys(System):
    """响应 _SpawnWaveEv，在当前场景追加新波次敌人。"""

    query = Query().ro_singleton(EventQueue, Score)
    priority = 65

    def __init__(self, scene=None):
        self.scene = scene

    def update(self, ctx):
        for _ in ctx.singleton(EventQueue).drain_type(_SpawnWaveEv):
            sc = ctx.singleton(Score)
            for e in _make_enemies(ctx._world, sc):
                if self.scene:
                    self.scene.track(e)


class MenuScene(Scene):
    scene_id = "menu"

    def on_enter(self, world):
        cfg = world.get_singleton(GameConfig)
        fonts = world.get_singleton(Fonts)
        if not fonts.med:
            fonts.big = pygame.font.SysFont("Arial", 58, bold=True)
            fonts.med = pygame.font.SysFont("Arial", 30, bold=True)
            fonts.sm = pygame.font.SysFont("Arial", 20)
        sc = world.get_singleton(Score)
        sc.val = 0
        sc.wave = 1
        sc.hp_mul = 1.0
        sf = world.get_singleton(StarField)
        sf.data = []
        world.add_system(BgRenderSys(), stage="Render", scene_id=self.scene_id)

        class MenuTextSys(System):
            query = Query().ro_singleton(
                RenderBuffer, Time, Fonts, GameConfig, EventQueue, SceneRequest
            )
            priority = 815

            def update(s, ctx):
                buf = ctx.singleton_rw(RenderBuffer)
                f = ctx.singleton(Fonts)
                cfg2 = ctx.singleton(GameConfig)
                t = ctx.singleton(Time)
                pulse = abs(math.sin(t.elapsed_real * 2))
                buf.push(
                    TextCmd(
                        "★ STAR WORLD ★",
                        f.big,
                        (int(30 + 225 * pulse), int(100 + 155 * pulse), 255),
                        (cfg2.width // 2, cfg2.height // 2 - 80),
                    )
                )
                buf.push(
                    TextCmd(
                        "A pygame × ECS demo",
                        f.sm,
                        (120, 180, 220),
                        (cfg2.width // 2, cfg2.height // 2 - 20),
                    )
                )
                buf.push(
                    TextCmd(
                        "SPACE / ENTER  to start",
                        f.med,
                        (200, 240, 255),
                        (cfg2.width // 2, cfg2.height // 2 + 60),
                    )
                )
                buf.push(
                    TextCmd(
                        "WASD / ↑↓←→  move    ESC  quit",
                        f.sm,
                        (80, 120, 160),
                        (cfg2.width // 2, cfg2.height // 2 + 110),
                    )
                )
                import pygame as pg

                for ev in ctx.singleton(EventQueue).drain_type(KeyDownEvent):
                    if ev.key in (pg.K_SPACE, pg.K_RETURN):
                        r = ctx.singleton_rw(SceneRequest)
                        r.action = "switch"
                        r.scene_id = "game"

        world.add_system(MenuTextSys(), stage="Render", scene_id=self.scene_id)
        world.add_system(InputSys(), stage="PreUpdate", scene_id=self.scene_id)

    def on_exit(self, world):
        pass


class GameScene(Scene):
    scene_id = "game"

    def on_enter(self, world):
        systems = [
            (InputSys(), "PreUpdate"),
            (PlayerMoveSys(), "Update"),
            (AiSys(), "Update"),
            (MoveSys(), "Update"),
            (BulletMoveSys(), "Update"),
            (ShootSys(self), "Update"),
            (HitSys(), "PostUpdate"),
            (PlayerHitSys(), "PostUpdate"),
            (DmgSys(), "PostUpdate"),
            (DeathSys(), "PostUpdate"),
            (ParticleSys(self), "PostUpdate"),
            (ScoreSys(), "PostUpdate"),
            (WaveSys(), "PostUpdate"),
            (SpawnWaveSys(self), "PostUpdate"),
            (BgRenderSys(), "Render"),
            (EntityRenderSys(), "Render"),
            (HUDRenderSys(), "Render"),
        ]
        for sys, stage in systems:
            world.add_system(sys, stage=stage, scene_id=self.scene_id)
        sc = world.get_singleton(Score)
        sf = world.get_singleton(StarField)
        sf.data = []
        pe = (
            world.spawn()
            .with_(Pos(640, 500), Vel(0, 0), Hp(200, 200), PlayerTag())
            .build()
        )
        self.track(pe)
        for e in _make_enemies(world, sc):
            self.track(e)

    def on_exit(self, world):
        pass


class GameOverScene(Scene):
    scene_id = "gameover"

    def on_enter(self, world):
        cfg = world.get_singleton(GameConfig)
        sc = world.get_singleton(Score)
        sf = world.get_singleton(StarField)
        sf.data = []
        world.add_system(BgRenderSys(), stage="Render", scene_id=self.scene_id)
        world.add_system(InputSys(), stage="PreUpdate", scene_id=self.scene_id)
        val = sc.val
        wave = sc.wave

        class GameOverTextSys(System):
            query = Query().ro_singleton(
                RenderBuffer, Time, Fonts, GameConfig, EventQueue, SceneRequest
            )
            priority = 815

            def update(s, ctx):
                buf = ctx.singleton_rw(RenderBuffer)
                f = ctx.singleton(Fonts)
                cfg2 = ctx.singleton(GameConfig)
                t = ctx.singleton(Time)
                p = abs(math.sin(t.elapsed_real * 2))
                buf.push(
                    TextCmd(
                        "GAME OVER",
                        f.big,
                        (255, int(60 + 80 * p), int(60 + 80 * p)),
                        (cfg2.width // 2, cfg2.height // 2 - 90),
                    )
                )
                buf.push(
                    TextCmd(
                        f"SCORE  {val:06d}",
                        f.med,
                        (0, 210, 255),
                        (cfg2.width // 2, cfg2.height // 2 - 20),
                    )
                )
                buf.push(
                    TextCmd(
                        f"Reached wave {wave}",
                        f.sm,
                        (180, 180, 220),
                        (cfg2.width // 2, cfg2.height // 2 + 30),
                    )
                )
                buf.push(
                    TextCmd(
                        "SPACE / ENTER  to retry",
                        f.med,
                        (200, 240, int(200 + 55 * p)),
                        (cfg2.width // 2, cfg2.height // 2 + 90),
                    )
                )
                import pygame as pg

                for ev in ctx.singleton(EventQueue).drain_type(KeyDownEvent):
                    if ev.key in (pg.K_SPACE, pg.K_RETURN):
                        s2 = ctx.singleton_rw(SceneRequest)
                        s2.action = "switch"
                        s2.scene_id = "menu"

        world.add_system(GameOverTextSys(), stage="Render", scene_id=self.scene_id)

    def on_exit(self, world):
        pass


# ── Main ─────────────────────────────────────────────────────────────
def main():
    app = (
        App()
        .add_module(
            CoreModule(
                GameConfig(
                    width=1024, height=680, fps=60, title="★ star_world pygame demo ★"
                )
            )
        )
        .add_module(PygameModule(clear_color=(5, 5, 18), esc_to_quit=True))
    )
    app.world.add_singleton(Keys())
    app.world.add_singleton(Mouse())
    app.world.add_singleton(Score())
    app.world.add_singleton(StarField())
    app.world.add_singleton(Fonts())
    app.register_scene(MenuScene)
    app.register_scene(GameScene)
    app.register_scene(GameOverScene)
    app.scene_manager.activate("menu")
    app.run()


if __name__ == "__main__":
    main()
