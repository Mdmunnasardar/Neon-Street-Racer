"""Neon ground, lights, fog and skyline (Task 2)."""
import random
from panda3d.core import (AmbientLight, CardMaker, DirectionalLight, Fog, PNMImage,
                          Texture, TextureStage, Vec4)
import config
from shapes import make_box


def _grid_texture(size=256, line=3):
    img = PNMImage(size, size, 3)
    img.fill(0.01, 0.0, 0.05)
    for i in range(size):
        for t in range(line):
            for (x, y) in ((i, t), (t, i)):
                img.setXel(x, y, 0.0, 0.85, 1.0)
    tex = Texture("grid")
    tex.load(img)
    tex.setWrapU(Texture.WMRepeat)
    tex.setWrapV(Texture.WMRepeat)
    tex.setMinfilter(Texture.FTLinearMipmapLinear)
    tex.setAnisotropicDegree(8)
    return tex


def build_environment(base, avoid=None):
    """avoid(x, y) -> True means 'do not put a building here' (used to keep the track clear)."""
    render = base.render
    root = render.attachNewNode("environment")

    # ground (flat card lying on XY plane, tiled neon grid)
    size = 3000
    cm = CardMaker("ground")
    cm.setFrame(-size / 2, size / 2, -size / 2, size / 2)
    ground = root.attachNewNode(cm.generate())
    ground.setP(-90)
    ground.setTexture(_grid_texture())
    ground.setTexScale(TextureStage.getDefault(), size / 20.0, size / 20.0)
    ground.setLightOff()

    # lights
    amb = AmbientLight("ambient")
    amb.setColor(Vec4(0.42, 0.42, 0.58, 1))
    render.setLight(render.attachNewNode(amb))
    sun = DirectionalLight("sun")
    sun.setColor(Vec4(0.9, 0.9, 1.0, 1))
    sun_np = render.attachNewNode(sun)
    sun_np.setHpr(-35, -55, 0)
    render.setLight(sun_np)

    # fog + sky colour
    bg = config.COLORS["bg"]
    base.setBackgroundColor(*bg)
    fog = Fog("fog")
    fog.setColor(*bg[:3])
    fog.setExpDensity(config.FOG_DENSITY)
    render.setFog(fog)

    # skyline of dark buildings with neon roof strips (decoration, far from the start)
    rng = random.Random(7)
    neon = [config.COLORS["cyan"], config.COLORS["magenta"], config.COLORS["yellow"]]
    for _ in range(130):
        x, y = rng.uniform(-750, 750), rng.uniform(-750, 750)
        if avoid is not None and avoid(x, y):
            continue
        w, d, h = rng.uniform(10, 24), rng.uniform(10, 24), rng.uniform(14, 70)
        b = make_box(w, d, h, (0.05, 0.05, 0.14, 1), "building")
        b.reparentTo(root)
        b.setPos(x, y, h / 2)
        strip = make_box(w + 0.4, d + 0.4, 0.6, rng.choice(neon), "neon_strip")
        strip.reparentTo(root)
        strip.setPos(x, y, h)
        strip.setLightOff()
    return root