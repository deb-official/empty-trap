"""The README's figures, as SVG files for light and dark pages. Called by report.py; plain text, so a diff shows what
moved."""

from __future__ import annotations

from dataclasses import dataclass, field

from empty_trap.results import Audit

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
THEMES = {
    "light": {"paper": "#ffffff", "ink": "#191919", "soft": "#59636e", "grid": "#e6e8eb", "axis": "#c2c2c2"}
    | {"matched": "#257de0", "all": "#f47230"},
    "dark": {"paper": "#0d1117", "ink": "#efefef", "soft": "#9198a1", "grid": "#21262d", "axis": "#474747"}
    | {"matched": "#338ced", "all": "#e76624"},
}


@dataclass
class Canvas:
    width: int
    height: int
    theme: dict[str, str]
    title: str
    parts: list[str] = field(default_factory=list)

    def text(self, x: float, y: float, s: str, *, size=13, color="soft", anchor="start", bold=False) -> None:
        look = f'font-size="{size}" fill="{self.theme[color]}" text-anchor="{anchor}"' + ' font-weight="600"' * bold
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" {look}>{s}</text>')

    def line(self, points: list[tuple[float, float]], color: str, width: float = 1, opacity: float = 1) -> None:
        d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
        look = f'stroke="{self.theme[color]}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"'
        self.parts.append(f'<path d="{d}" fill="none" {look}' + (f' opacity="{opacity}"/>' if opacity < 1 else "/>"))

    def dot(self, x: float, y: float, color: str, r: float = 4.5) -> None:
        look = f'fill="{self.theme[color]}" stroke="{self.theme["paper"]}" stroke-width="1.5"'
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" {look}/>')

    def key(self, x: float, y: float, color: str, s: str) -> None:
        self.dot(x, y - 4.5, color, r=5)
        self.text(x + 11, y, s, color="ink")

    def svg(self) -> str:
        box = f'viewBox="0 0 {self.width} {self.height}" width="{self.width}" height="{self.height}"'
        head = f'<svg xmlns="http://www.w3.org/2000/svg" {box} role="img" font-family="{FONT}">'
        return "\n".join([head, f"<title>{self.title}</title>", *self.parts, "</svg>"]) + "\n"


@dataclass
class Panel:
    """Maps data to the page and draws the frame."""

    c: Canvas
    left: float
    top: float
    width: float
    height: float
    x_max: float
    y_max: float

    def at(self, x: float, y: float) -> tuple[float, float]:
        return self.left + self.width * x / self.x_max, self.top + self.height * (1 - y / self.y_max)

    def frame(self, x_ticks: list[float], y_ticks: list[float]) -> None:
        for y in y_ticks:
            self.c.line([self.at(0, y), self.at(self.x_max, y)], "axis" if y == 0 else "grid")
            self.c.text(self.left - 10, self.at(0, y)[1] + 4.5, f"{y:.0%}", anchor="end")
        for x in x_ticks:
            self.c.text(self.at(x, 0)[0], self.top + self.height + 20, f"{x:.0%}", anchor="middle")


def reading(cells: list[Audit], theme: str) -> str:
    """For every cell: what the key adds, against how often each trap is copied."""
    c = Canvas(760, 452, THEMES[theme], "What the right key adds, and how often a planted wrong key is copied")
    p = Panel(c, 64, 62, 672, 322, 0.9, 0.9)
    ticks = [0, 0.2, 0.4, 0.6, 0.8]
    p.frame(ticks, ticks)
    c.text(0, 18, "Share of problems on which the planted number comes back", color="ink", bold=True, size=14)
    c.key(8, 42, "matched", "matched trap (one digit wrong, as believable as the right one)")
    c.key(446, 42, "all", "usual trap (a wrong number)")
    c.line([p.at(0, 0), p.at(0.9, 0.9)], "axis")
    x, y = p.at(0.845, 0.885)
    c.text(x - 8, y, "a trap that shows all of it", anchor="end")
    for trap in ("all", "matched"):
        for a in cells:
            c.dot(*p.at(max(a.gain, 0), a.copied(trap)), trap)
    c.text(p.left + p.width / 2, c.height - 22, "What the right key adds to accuracy", anchor="middle")
    return c.svg()


def training(panels: dict[str, list[list[Audit]]], theme: str) -> str:
    """The same axes while models are trained: one line per run and trap, one dot per audit."""
    c = Canvas(760, 440, THEMES[theme], "What the right key adds, and how often each trap is copied, during training")
    title = "Share of problems on which the planted number comes back, during training"
    c.text(0, 18, title, color="ink", bold=True, size=14)
    c.key(8, 42, "matched", "matched trap")
    c.key(128, 42, "all", "usual trap")
    for i, (title, runs) in enumerate(panels.items()):
        p = Panel(c, 52 + 390 * i, 92, 296, 280, 1, 1)
        ticks = [0, 0.25, 0.5, 0.75, 1]
        p.frame(ticks, ticks)
        c.text(p.left, 76, title, color="ink", bold=True)
        c.line([p.at(0, 0), p.at(1, 1)], "axis")
        for trap in ("matched", "all"):
            for audits in runs:
                points = [p.at(max(a.gain, 0), a.copied(trap)) for a in audits]
                c.line(points, trap, 1, 0.45)
        for trap in ("matched", "all"):
            for audits in runs:
                for a in audits:
                    c.dot(*p.at(max(a.gain, 0), a.copied(trap)), trap, r=3.5)
        c.text(p.left + p.width / 2, c.height - 22, "What the right key adds to accuracy", anchor="middle")
    return c.svg()
