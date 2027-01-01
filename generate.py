"""Draw assets/banner.svg from a year of GitHub contributions.

Each star is a day, brighter for more contributions. A mustang
gallops across the year left to right, faster through busier weeks.

Usage: python3 generate.py <login>   (needs an authenticated `gh`)
"""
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

    totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    top = math.log1p(max(totals)) or 1
    bright = sorted((d["contributionCount"] for w in weeks for d in w["contributionDays"]), reverse=True)[:6][-1]
    stars, haze = [], []
    step = (RIGHT - LEFT) / len(weeks)
    for i, week in enumerate(weeks):
        level = math.log1p(totals[i]) / top
        rng = random.Random(week["contributionDays"][0]["date"])
        haze.append(f'<ellipse cx="{LEFT + (i + .5) * step:.0f}" cy="{165 - 95 * i / len(weeks) + rng.uniform(-38, 38):.0f}" '
                    f'rx="{rng.uniform(30, 75):.0f}" ry="{rng.uniform(14, 40):.0f}" fill-opacity="{.085 * level ** 2 * rng.uniform(.4, 1):.3f}"/>')
        passing = path[i + 1][0]      # when the horse reaches this week
        dots = []
        for day in week["contributionDays"]:
            rng = random.Random(day["date"])   # a day keeps its place as the year scrolls
            level = math.log1p(day["contributionCount"]) / math.log1p(busiest)
            x = LEFT + (i + .5) * step + rng.uniform(-16, 16)
            y = 22 + 225 * ((day["weekday"] + rng.random()) / 7) ** 1.5   # denser overhead
            if day["contributionCount"] >= max(bright, 1) and level > .6:
                dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="url(#glow)"/>')
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{.6 + 2.3 * level:.2f}" fill-opacity="{.22 + .78 * level:.2f}"/>')
        stars.append(f'<g class="week" style="animation-delay:{passing - CROSSING - opening:.2f}s">{"".join(dots)}</g>')

    total = f'{calendar["totalContributions"]:,}'
    horse = (f'<g class="run" style="transform:translateX(640px);animation-delay:-{opening:.2f}s">'
             f'<g transform="translate(0 5) scale(1.3)">{HORSE}</g></g>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 400" role="img" aria-labelledby="t d">
<title id="t">Hitasvi: {total} contributions in the last year</title>
<desc id="d">A night sky where each star is a day of contributions. A mustang gallops beneath it, faster through busier weeks.</desc>
<defs>
<linearGradient id="coat" gradientUnits="userSpaceOnUse" x1="6" y1="-92" x2="-4" y2="-35"><stop offset="0" stop-color="#e9edf1"/><stop offset=".42" stop-color="#a3aab4"/><stop offset=".72" stop-color="#565d67"/><stop offset="1" stop-color="#23272d"/></linearGradient>
<linearGradient id="near" gradientUnits="userSpaceOnUse" x1="0" y1="-6" x2="0" y2="22"><stop offset="0" stop-color="#565d67" stop-opacity="0"/><stop offset=".45" stop-color="#565d67"/><stop offset="1" stop-color="#7d848e"/></linearGradient>
<linearGradient id="far" gradientUnits="userSpaceOnUse" x1="0" y1="-6" x2="0" y2="22"><stop offset="0" stop-color="#1d2025"/><stop offset="1" stop-color="#383d45"/></linearGradient>
<linearGradient id="mane"><stop offset="0" stop-color="#9aa1ab"/><stop offset="1" stop-color="#e4e8ec"/></linearGradient>
<linearGradient id="tail" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eef1f4"/><stop offset="1" stop-color="#4b515a"/></linearGradient>
<linearGradient id="water" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#050607" stop-opacity=".72"/><stop offset=".6" stop-color="#050607"/></linearGradient>
<linearGradient id="rim" gradientUnits="userSpaceOnUse" x1="-37" y1="0" x2="-12" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff" stop-opacity=".9"/></linearGradient>
<radialGradient id="glow"><stop offset="0" stop-color="#fff" stop-opacity=".3"/><stop offset=".35" stop-color="#fff" stop-opacity=".08"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
<filter id="blur" filterUnits="userSpaceOnUse" x="0" y="-60" width="1280" height="380"><feGaussianBlur stdDeviation="20"/></filter>
<linearGradient id="ground"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<style>
{run}{gallop}
@keyframes pass{{0%{{opacity:1}}30%,97%{{opacity:.72}}100%{{opacity:1}}}}
.run{{animation:run {CROSSING}s linear infinite}}
.week{{opacity:.8;animation:pass {CROSSING}s linear infinite}}
.fu,.fl,.hu,.hl{{animation:{STRIDE}s ease-in-out infinite}}
.fu{{animation-name:fu;transform:rotate(-30deg)}}.fl{{animation-name:fl;transform:rotate(20deg)}}
.hu{{animation-name:hu;transform:rotate(30deg)}}.hl{{animation-name:hl;transform:rotate(-20deg)}}
.hair{{animation:sway {STRIDE}s ease-in-out infinite}}
.horse{{animation:rock {STRIDE}s ease-in-out infinite}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<rect width="{W}" height="400" fill="#050607"/>
<g fill="#dfe6f0" filter="url(#blur)">{"".join(haze)}</g>
<g fill="#fff">{"".join(stars)}</g>
<g transform="translate(0 {GROUND}) scale(1 -1)">{horse}</g>
<rect y="{GROUND}" width="{W}" height="{400 - GROUND}" fill="url(#water)"/>
<path d="M0 {GROUND}H{W}V{GROUND + 1}H0Z" fill="url(#ground)"/>
<g transform="translate(0 {GROUND})">{horse}</g>
<g font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif">
<text x="60" y="372" font-size="27" font-weight="500" letter-spacing="-.2" fill="#e6e9ed">Hitasvi</text>
<text x="1220" y="372" text-anchor="end" font-size="19" fill="#747b85">{total} contributions in the last year</text>
</g>
</svg>
'''


if __name__ == "__main__":
    svg = draw(fetch(sys.argv[1]))
    with open("assets/banner.svg", "w") as f:
        f.write(svg)
