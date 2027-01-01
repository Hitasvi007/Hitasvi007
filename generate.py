"""Draw assets/banner.svg from a year of GitHub contributions.

Each star is a day, brighter for more contributions. A mustang
gallops across the year left to right, faster through busier weeks, and the
ground fills behind it like a playback bar. Each ray of the aurora is a day too.

Usage: python3 generate.py <login>   (needs an authenticated `gh`)
"""
import datetime
import json
import math
import random
import subprocess
import sys

W, GROUND = 1280, 318
LEFT, RIGHT = 60, 1220          # first and last week
START, END = -130, W + 130      # off screen, so the loop has no visible jump
CROSSING = 20                   # seconds to cross the banner
STRIDE = 0.8                    # seconds per gallop stride
WAVES, SHIMMER = 8, 7           # groups of rays brightening in turn, and seconds per ripple

QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount}}}}}}"""


def fetch(login):
    out = subprocess.run(["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={login}"],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def pace(weeks):
    """Return [(seconds, x)] for one crossing."""
    totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    top = math.log1p(max(totals)) or 1
    step = (RIGHT - LEFT) / len(weeks)
    # Busiest week runs at 2.5x the speed of an empty one.
    speeds = [1 + 1.5 * math.log1p(t) / top for t in totals]
    legs = [(LEFT - START, speeds[0])] + [(step, s) for s in speeds] + [(END - RIGHT, speeds[-1])]
    scale = sum(d / s for d, s in legs) / CROSSING
    t, x, path = 0, START, [(0, START)]
    for d, s in legs:
        t, x = t + d / (s * scale), x + d
        path.append((t, x))
    assert abs(t - CROSSING) < 1e-6 and abs(x - END) < 1e-6
    return path


def frames(name, stops):
    return f"@keyframes {name}{{" + "".join(f"{p:.2f}%{{transform:{v}}}" for p, v in stops) + "}"


def leg(kind, x, y, phase, shade):
    upper, lower = {
        "f": ("M-5 -4Q0 -8 5 -3Q4 10 2.6 20H-2.4Q-3 10 -5 -4Z", 20),
        "h": ("M-9 -6Q0 -12 9 -5Q8 8 2.8 21H-2.6Q-5 10 -9 -6Z", 21),
    }[kind]
    delay = f'style="animation-delay:-{phase * STRIDE:.2f}s"'
    return (f'<g transform="translate({x} {y})" fill="url(#{shade})"><g class="{kind}u" {delay}><path d="{upper}"/>'
            f'<g transform="translate(0 {lower})"><g class="{kind}l" {delay}>'
            f'<path fill="{ {"near": "#7d848e", "far": "#383d45"}[shade] }" d="M-2.6 -2H2.6L1.7 15L3.6 21.5H-2.2L-1.5 15Z"/></g></g></g></g>')


def hair(d, x, y, angle, size, lag):
    return (f'<g transform="translate({x} {y}) rotate({angle}) scale({size})">'
            f'<path class="hair" style="animation-delay:-{(1 - lag) * STRIDE:.2f}s" d="{d}"/></g>')


LOCK = "M4 -2C-6 -9 -17 -9 -29 -3C-22 -3 -17 -1 -12 2C-7 5 -2 5 3 5Z"
TAIL = "M3 -4C-10 -11 -24 -9 -36 -4C-44 -1 -52 -1 -61 -6C-54 4 -44 7 -34 5C-22 2 -10 4 2 6Z"
TOPLINE = ("M-37 -53C-33 -63 -22 -64 -12 -61C-4 -59 4 -60 12 -64C22 -70 30 -82 39 -88"
           "L42 -94L45 -87C51 -83 57 -76 62 -70")
HORSE = ('<g class="horse">'
         + leg("f", 23, -43, .42, "far") + leg("h", -25, -47, .88, "far")
         + '<g fill="url(#tail)">' + hair(TAIL, -34, -55, -7, .85, .5) + hair(TAIL, -34, -54, 9, .78, .62)
         + hair(TAIL, -34, -55, 1, 1, .56) + '</g>'
         + '<path d="M-35 -57C-31 -63 -22 -64 -12 -61C-4 -59 4 -60 12 -64C22 -70 30 -82 39 -88L42 -94L45 -87'
         'C51 -83 57 -76 62 -70C63 -66 59 -64 55 -66C51 -70 48 -72 44 -72C39 -67 37 -58 33 -50'
         'C31 -42 26 -37 18 -36C8 -34 -4 -36 -14 -41C-20 -36 -30 -36 -36 -44C-39 -49 -38 -54 -35 -57Z" fill="url(#coat)"/>'
         + f'<path d="{TOPLINE}" fill="none" stroke="url(#rim)" stroke-width="1.3" stroke-linejoin="round" stroke-linecap="round"/>'
         + '<g fill="url(#mane)"><path d="M43 -91C34 -95 26 -90 20 -83C14 -77 8 -70 4 -62C14 -63 30 -75 42 -86Z" fill="#c9ced6"/>' + "".join(
             hair(LOCK, x, y, a, z, lag) for x, y, a, z, lag in
             [(15, -65, -22, .62, .7), (21, -70, -20, .78, .65), (28, -77, -16, .9, .6), (34, -83, -10, .95, .55), (40, -88, -2, .9, .5)])
         + '</g>' + leg("f", 25, -43, .56, "near") + leg("h", -27, -47, 0, "near") + '</g>')


def aurora(days, busiest):
    """Two folded curtains of light. Each day is one ray: busier days burn taller and brighter."""
    raw = [math.log1p(d["contributionCount"]) / math.log1p(busiest) for d in days]
    gap = (RIGHT - LEFT) / len(days)

    def curtain(base, folds, reach, tall, strength, width):
        waves = [[] for _ in range(WAVES)]
        for i, day in enumerate(days):
            near = raw[max(0, i - reach):i + reach + 1]
            level = (sum(near) / len(near) + raw[i]) / 2
            grain = random.Random(day["date"] + str(tall)).uniform(.7, 1.15)
            edge = min(1, i / 55, (len(days) - i) / 34)
            x = LEFT + i * gap
            y = base + sum(a * math.sin(x / l + p) for a, l, p in folds)
            h = tall * (.4 + .95 * level) * grain
            waves[i // 6 % WAVES].append(
                f'<rect x="{x:.0f}" y="{y - h:.0f}" width="{width}" height="{h:.0f}" opacity="{min(1, strength * (.04 + 1.5 * level ** 1.3) * grain * edge):.2f}"/>')
        return "".join(f'<g class="ray" style="animation-delay:-{k * SHIMMER / WAVES:.2f}s">{"".join(w)}</g>' for k, w in enumerate(waves))

    back = curtain(188, [(18, 150, 1.5), (8, 61, 0)], 10, 130, .45, 12)
    front = curtain(226, [(18, 118, 0), (9, 47, 2)], 3, 178, .95, 7)
    return (f'<g fill="url(#far-ray)" filter="url(#haze)">{back}</g>'
            f'<g fill="url(#near-ray)" filter="url(#soft)">{front}</g>')


def draw(calendar):
    weeks = calendar["weeks"]
    path = pace(weeks)
    opening = CROSSING * .45         # start mid-crossing, not on an empty road
    busiest = max(d["contributionCount"] for w in weeks for d in w["contributionDays"]) or 1

    run = frames("run", [(t / CROSSING * 100, f"translateX({x:.1f}px)") for t, x in path])
    gallop = "".join([
        frames("fu", [(0, "rotate(-48deg)"), (38, "rotate(40deg)"), (68, "rotate(-22deg)"), (86, "rotate(-62deg)"), (100, "rotate(-48deg)")]),
        frames("fl", [(0, "rotate(4deg)"), (38, "rotate(8deg)"), (58, "rotate(98deg)"), (74, "rotate(66deg)"), (90, "rotate(4deg)"), (100, "rotate(4deg)")]),
        frames("hu", [(0, "rotate(-26deg)"), (38, "rotate(56deg)"), (62, "rotate(26deg)"), (84, "rotate(-36deg)"), (100, "rotate(-26deg)")]),
        frames("hl", [(0, "rotate(-12deg)"), (38, "rotate(2deg)"), (60, "rotate(-66deg)"), (82, "rotate(-34deg)"), (100, "rotate(-12deg)")]),
        frames("sway", [(0, "rotate(-7deg) skewY(5deg)"), (50, "rotate(7deg) skewY(-5deg)"), (100, "rotate(-7deg) skewY(5deg)")]),
        frames("rock", [(0, "translateY(1px) rotate(3deg)"), (50, "translateY(-4px) rotate(-4deg)"), (100, "translateY(1px) rotate(3deg)")]),
    ])

    bright = sorted((d["contributionCount"] for w in weeks for d in w["contributionDays"]), reverse=True)[:6][-1]
    stars = []
    step = (RIGHT - LEFT) / len(weeks)
    sky = aurora([d for w in weeks for d in w["contributionDays"]], busiest)
    first, last = (datetime.date.fromisoformat(d["date"]) for d in (weeks[0]["contributionDays"][0], weeks[-1]["contributionDays"][-1]))
    for i, week in enumerate(weeks):
        passing = path[i + 1][0]      # when the horse reaches this week
        dots = []
        for day in week["contributionDays"]:
            rng = random.Random(day["date"])   # a day keeps its place as the year scrolls
            level = math.log1p(day["contributionCount"]) / math.log1p(busiest)
            x = LEFT + (i + .5) * step + rng.uniform(-16, 16)
            y = 14 + 165 * rng.random() ** 1.25   # dense overhead, thinning down into the aurora
            if day["contributionCount"] >= max(bright, 1) and level > .6:
                dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="16" fill="url(#glow)"/>')
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{.7 + 2.7 * level:.2f}" fill-opacity="{min(1, .25 + 1.1 * level):.2f}"/>')
        stars.append(f'<g class="week" style="animation-delay:{passing - CROSSING - opening:.2f}s">{"".join(dots)}</g>')

    total = f'{calendar["totalContributions"]:,}'
    horse = (f'<g class="run" style="transform:translateX(640px);animation-delay:-{opening:.2f}s">'
             f'<g transform="translate(0 5) scale(1.3)">{HORSE}</g></g>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 400" role="img" aria-labelledby="t d">
<title id="t">Hitasvi: {total} contributions in the last year</title>
<desc id="d">A night sky where each star, and each ray of the northern lights, is a day of contributions. A mustang gallops beneath it, faster through busier weeks.</desc>
<defs>
<linearGradient id="coat" gradientUnits="userSpaceOnUse" x1="6" y1="-92" x2="-4" y2="-35"><stop offset="0" stop-color="#e9edf1"/><stop offset=".42" stop-color="#a3aab4"/><stop offset=".72" stop-color="#565d67"/><stop offset="1" stop-color="#23272d"/></linearGradient>
<linearGradient id="near" gradientUnits="userSpaceOnUse" x1="0" y1="-6" x2="0" y2="22"><stop offset="0" stop-color="#565d67" stop-opacity="0"/><stop offset=".45" stop-color="#565d67"/><stop offset="1" stop-color="#7d848e"/></linearGradient>
<linearGradient id="far" gradientUnits="userSpaceOnUse" x1="0" y1="-6" x2="0" y2="22"><stop offset="0" stop-color="#1d2025"/><stop offset="1" stop-color="#383d45"/></linearGradient>
<linearGradient id="mane"><stop offset="0" stop-color="#9aa1ab"/><stop offset="1" stop-color="#e4e8ec"/></linearGradient>
<linearGradient id="tail" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eef1f4"/><stop offset="1" stop-color="#4b515a"/></linearGradient>
<linearGradient id="water" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#050607" stop-opacity=".72"/><stop offset=".6" stop-color="#050607"/></linearGradient>
<linearGradient id="rim" gradientUnits="userSpaceOnUse" x1="-37" y1="0" x2="-12" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff" stop-opacity=".9"/></linearGradient>
<radialGradient id="glow"><stop offset="0" stop-color="#fff" stop-opacity=".3"/><stop offset=".35" stop-color="#fff" stop-opacity=".08"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
<linearGradient id="near-ray" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c13bd6" stop-opacity="0"/><stop offset=".18" stop-color="#b23fdc" stop-opacity=".14"/><stop offset=".34" stop-color="#8f42e0" stop-opacity=".4"/><stop offset=".54" stop-color="#2f8fd0" stop-opacity=".5"/><stop offset=".7" stop-color="#17d69a" stop-opacity=".8"/><stop offset=".9" stop-color="#5dffa0"/><stop offset="1" stop-color="#b8ffb0" stop-opacity="0"/></linearGradient>
<linearGradient id="far-ray" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e0409a" stop-opacity="0"/><stop offset=".35" stop-color="#a040e0" stop-opacity=".6"/><stop offset=".75" stop-color="#1fc8a8"/><stop offset="1" stop-color="#1fc8a8" stop-opacity="0"/></linearGradient>
<radialGradient id="shore" cx=".5" cy="0" r="1" gradientTransform="translate(.25 0) scale(.5 1)"><stop offset="0" stop-color="#2fe59a" stop-opacity=".1"/><stop offset="1" stop-color="#2fe59a" stop-opacity="0"/></radialGradient>
<filter id="soft" filterUnits="userSpaceOnUse" x="0" y="-40" width="1280" height="340"><feGaussianBlur stdDeviation="3.2 5"/></filter>
<filter id="haze" filterUnits="userSpaceOnUse" x="0" y="-40" width="1280" height="340"><feGaussianBlur stdDeviation="11 9"/></filter>
<clipPath id="pool"><rect y="{GROUND}" width="{W}" height="64"/></clipPath>
<clipPath id="bar"><rect x="{LEFT}" y="{GROUND - 1}" width="{RIGHT - LEFT}" height="3" rx="1.5"/></clipPath>
</defs>
<style>
{run}{gallop}
@keyframes shimmer{{0%,100%{{opacity:1}}50%{{opacity:.5}}}}
@keyframes pass{{0%{{opacity:1}}30%,97%{{opacity:.85}}100%{{opacity:1}}}}
.run{{animation:run {CROSSING}s linear infinite}}
.ray{{animation:shimmer {SHIMMER}s ease-in-out infinite}}
.week{{opacity:.8;animation:pass {CROSSING}s linear infinite}}
.fu,.fl,.hu,.hl{{animation:{STRIDE}s ease-in-out infinite}}
.fu{{animation-name:fu;transform:rotate(-30deg)}}.fl{{animation-name:fl;transform:rotate(20deg)}}
.hu{{animation-name:hu;transform:rotate(30deg)}}.hl{{animation-name:hl;transform:rotate(-20deg)}}
.hair{{animation:sway {STRIDE}s ease-in-out infinite}}
.horse{{animation:rock {STRIDE}s ease-in-out infinite}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<rect width="{W}" height="400" fill="#050607"/>
{sky}
<g fill="#fff">{"".join(stars)}</g>
<g clip-path="url(#pool)"><g transform="translate(0 {GROUND}) scale(1 -1)">{horse}</g></g>
<rect y="{GROUND}" width="{W}" height="{400 - GROUND}" fill="url(#water)"/>
<rect y="{GROUND}" width="{W}" height="60" fill="url(#shore)"/>
<g clip-path="url(#bar)"><rect y="{GROUND - 1}" width="{W}" height="3" fill="#fff" fill-opacity=".16"/>
<rect class="run" x="{-2 * W}" y="{GROUND - 1}" width="{2 * W}" height="3" fill="#fff" fill-opacity=".85" style="transform:translateX(640px);animation-delay:-{opening:.2f}s"/></g>
<g transform="translate(0 {GROUND})">{horse}</g>
<g font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif">
<text x="60" y="344" font-size="17" fill="#747b85">{first:%b %Y}</text>
<text x="1220" y="344" text-anchor="end" font-size="17" fill="#747b85">{last:%b %Y}</text>
<text x="60" y="381" font-size="27" font-weight="500" letter-spacing="-.2" fill="#e6e9ed">Hitasvi</text>
<text x="1220" y="380" text-anchor="end" font-size="19" fill="#747b85">{total} contributions in the last year</text>
</g>
</svg>
'''


if __name__ == "__main__":
    svg = draw(fetch(sys.argv[1]))
    with open("assets/banner.svg", "w") as f:
        f.write(svg)
