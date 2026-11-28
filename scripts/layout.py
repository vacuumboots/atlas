#!/usr/bin/env python3
"""Place the graph at build time.

The browser used to solve the layout on every load: a d3 force simulation started
when the page opened, so the first frame was a pile of circles settling into place,
the same build looked different to two people, and at a few thousand nodes the
simulation was the most expensive thing on the page.

Positions are data now. They are computed here, once, deterministically, and shipped
in the index. The map draws them and spends no CPU on physics.

Shape: eras are territory. Every era gets an anchor, nodes start around their own
anchor, and a damped force pass (pairwise repulsion, springs along typed edges, a
weak pull back to the era anchor) unfolds the clusters without letting eras dissolve
into one another. No randomness, no wall clock: the same vault always produces the
same picture, byte for byte.
"""

from __future__ import annotations

import math
from collections import defaultdict

ITERATIONS = 320
GOLDEN_ANGLE = 2.399963229728653
# A force layout comes out roughly round. The canvas is not: the header eats 126px
# and the rest is landscape, so a round cluster sits in a wide empty frame. Stretch
# horizontally at the end, which is a rendering decision, not a physics one.
STRETCH_X = 1.6
OVERLAP_PASSES = 14


def node_radius(degree: int) -> float:
    """The same radius the browser draws. Kept in step with nodeRadius() in app.js."""
    return max(9.0, min(26.0, 8 + math.sqrt(max(degree or 1, 1)) * 2.6))


def ideal_length(count: int) -> float:
    """Room per node. Small graphs get air, large ones stay legible when zoomed."""
    return max(70.0, 900.0 / math.sqrt(max(count, 1)))


def era_anchors(nodes: list[dict], k: float) -> dict[str, tuple[float, float]]:
    eras = sorted({node["era"] for node in nodes})
    if len(eras) == 1:
        return {eras[0]: (0.0, 0.0)}

    # Radius grows with the square root of the node count so an era's share of the
    # canvas stays roughly constant as the vault grows.
    ring = k * max(1.6, math.sqrt(len(nodes)) / math.sqrt(len(eras)))
    anchors = {}
    for index, era in enumerate(eras):
        angle = (2 * math.pi * index / len(eras)) - (math.pi / 2)
        anchors[era] = (ring * math.cos(angle), ring * math.sin(angle))
    return anchors


def seed(nodes: list[dict], anchors: dict[str, tuple[float, float]], k: float):
    """Start each era's busiest nodes near the anchor, the rest on a golden spiral.

    Degree order plus a fixed angle step means the initial arrangement is a function
    of the data alone, which is what makes the whole thing reproducible.
    """
    by_era: dict[str, list[dict]] = defaultdict(list)
    for node in nodes:
        by_era[node["era"]].append(node)

    points: dict[str, list[float]] = {}
    for era in sorted(by_era):
        group = sorted(by_era[era], key=lambda n: (-(n.get("degree") or 0), n["id"]))
        ax, ay = anchors[era]
        for index, node in enumerate(group):
            if index == 0:
                points[node["id"]] = [ax, ay]
                continue
            radius = k * 0.62 * math.sqrt(index)
            angle = index * GOLDEN_ANGLE
            points[node["id"]] = [
                ax + radius * math.cos(angle),
                ay + radius * math.sin(angle),
            ]
    return points


def relax_overlaps(
    points: dict[str, list[float]], radius: dict[str, float], k: float
) -> None:
    """Push apart any pair of circles that the force pass left touching.

    Repulsion is a force and forces leave residue; two circles on top of each other
    are one circle to a reader, so this last pass enforces the geometry directly.
    """
    ids = sorted(points)
    for _ in range(OVERLAP_PASSES):
        buckets: dict[tuple[int, int], list[str]] = defaultdict(list)
        for node_id in ids:
            x, y = points[node_id]
            buckets[(int(x // k), int(y // k))].append(node_id)

        moved = False
        for node_id in ids:
            x, y = points[node_id]
            gx, gy = int(x // k), int(y // k)
            for offset_x in (-1, 0, 1):
                for offset_y in (-1, 0, 1):
                    for other in buckets.get((gx + offset_x, gy + offset_y), ()):
                        if other <= node_id:
                            continue
                        ox, oy = points[other]
                        dx, dy = x - ox, y - oy
                        distance = math.hypot(dx, dy)
                        minimum = radius[node_id] + radius[other] + 10.0
                        if distance >= minimum:
                            continue
                        if distance < 1e-6:
                            dx, dy, distance = 0.01, 0.01, 0.01414
                        push = (minimum - distance) / 2.0
                        ux, uy = dx / distance, dy / distance
                        points[node_id][0] += ux * push
                        points[node_id][1] += uy * push
                        points[other][0] -= ux * push
                        points[other][1] -= uy * push
                        moved = True
        if not moved:
            break


def compute(nodes: list[dict], edges: list[dict]) -> dict[str, tuple[float, float]]:
    """Return {node id: (x, y)} for every node, deterministic and finite."""
    if not nodes:
        return {}

    k = ideal_length(len(nodes))
    anchors = era_anchors(nodes, k)
    points = seed(nodes, anchors, k)

    ids = sorted(points)
    radius = {node["id"]: node_radius(node.get("degree") or 0) for node in nodes}
    era_of = {node["id"]: node["era"] for node in nodes}

    links = [
        (edge["source"], edge["target"])
        for edge in edges
        if edge["source"] in points and edge["target"] in points
    ]

    cell = k
    for step in range(ITERATIONS):
        temperature = k * 0.5 * (1.0 - step / ITERATIONS)

        buckets: dict[tuple[int, int], list[str]] = defaultdict(list)
        for node_id in ids:
            x, y = points[node_id]
            buckets[(int(x // cell), int(y // cell))].append(node_id)

        force = {node_id: [0.0, 0.0] for node_id in ids}

        # Repulsion inside a 3x3 cell neighbourhood. One cell is one ideal edge
        # length, so anything that could push meaningfully is a neighbour.
        for node_id in ids:
            x, y = points[node_id]
            own_radius = radius[node_id]
            gx, gy = int(x // cell), int(y // cell)
            fx = fy = 0.0
            for offset_x in (-1, 0, 1):
                for offset_y in (-1, 0, 1):
                    for other in buckets.get((gx + offset_x, gy + offset_y), ()):
                        if other == node_id:
                            continue
                        ox, oy = points[other]
                        dx, dy = x - ox, y - oy
                        distance_squared = dx * dx + dy * dy
                        if distance_squared < 1e-9:
                            # Coincident seeds still have to separate, and the
                            # direction has to come from the ids, not from chance.
                            dx = 0.01 if node_id > other else -0.01
                            dy = 0.01
                            distance_squared = dx * dx + dy * dy
                        distance = math.sqrt(distance_squared)
                        push = (k * k) / distance
                        minimum = own_radius + radius[other] + 10.0
                        if distance < minimum:
                            push += (minimum - distance) * 2.2
                        fx += (dx / distance) * push
                        fy += (dy / distance) * push
            force[node_id][0] += fx
            force[node_id][1] += fy

        # Springs along the typed edges.
        for source, target in links:
            ax, ay = points[source]
            bx, by = points[target]
            dx, dy = ax - bx, ay - by
            distance = math.hypot(dx, dy) or 0.01
            pull = (distance * distance) / k * 0.9
            ux, uy = dx / distance, dy / distance
            force[source][0] -= ux * pull
            force[source][1] -= uy * pull
            force[target][0] += ux * pull
            force[target][1] += uy * pull

        # An era is territory, not a suggestion: a weak pull keeps its nodes from
        # wandering off, and repulsion is what keeps them from collapsing.
        for node_id in ids:
            ax, ay = anchors[era_of[node_id]]
            force[node_id][0] += (ax - points[node_id][0]) * 0.35
            force[node_id][1] += (ay - points[node_id][1]) * 0.35

        for node_id in ids:
            fx, fy = force[node_id]
            magnitude = math.hypot(fx, fy)
            if magnitude < 1e-9:
                continue
            scale = min(magnitude, temperature) / magnitude
            points[node_id][0] += fx * scale
            points[node_id][1] += fy * scale

    relax_overlaps(points, radius, k)

    for node_id in ids:
        points[node_id][0] *= STRETCH_X

    # Centre on the origin and round, so the payload is compact and the numbers in
    # the artifact are stable rather than 17 digits of float noise.
    xs = [p[0] for p in points.values()]
    ys = [p[1] for p in points.values()]
    mid_x = (min(xs) + max(xs)) / 2
    mid_y = (min(ys) + max(ys)) / 2
    return {
        node_id: (round(points[node_id][0] - mid_x, 1), round(points[node_id][1] - mid_y, 1))
        for node_id in ids
    }
