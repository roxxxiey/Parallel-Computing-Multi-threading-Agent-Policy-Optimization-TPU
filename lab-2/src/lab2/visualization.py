from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from PIL import Image, ImageDraw

from .city_map import CityMap
from .model import Frame

CELL_COLORS = {
    "1": (35, 42, 52),
    "0": (232, 236, 241),
    "2": (76, 132, 255),
    "3": (255, 184, 77),
    "4": (64, 180, 107),
}
AGENT_COLORS = {
    0: (35, 100, 230),
    1: (142, 68, 173),
    2: (0, 145, 130),
}


def save_map_png(city_map: CityMap, output_path: str | Path) -> None:
    values = {"1": 0, "0": 1, "2": 2, "3": 3, "4": 4}
    matrix = [[values[cell] for cell in row] for row in city_map.rows]
    figure, axis = plt.subplots(figsize=(8, 8))
    axis.imshow(
        matrix,
        cmap=ListedColormap(["#232A34", "#E8ECF1", "#4C84FF", "#FFB84D", "#40B46B"]),
        interpolation="nearest",
    )
    axis.set_title("Карта для 1–3 доставщиков")
    axis.set_xticks([])
    axis.set_yticks([])
    figure.tight_layout()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=180)
    plt.close(figure)


def _render_frame(city_map: CityMap, frame: Frame, scale: int = 18) -> Image.Image:
    image = Image.new("RGB", (city_map.width * scale, city_map.height * scale), "white")
    draw = ImageDraw.Draw(image)
    for row_index, row in enumerate(city_map.rows):
        for column_index, symbol in enumerate(row):
            x0, y0 = column_index * scale, row_index * scale
            draw.rectangle(
                (x0, y0, x0 + scale - 1, y0 + scale - 1),
                fill=CELL_COLORS[symbol],
            )
    for row, column in frame.bots:
        x0, y0 = column * scale, row * scale
        draw.ellipse(
            (x0 + 3, y0 + 3, x0 + scale - 4, y0 + scale - 4),
            fill=(220, 63, 63),
            outline=(125, 22, 22),
        )
    for agent_id, (row, column) in frame.agents.items():
        x0, y0 = column * scale, row * scale
        draw.rounded_rectangle(
            (x0 + 2, y0 + 2, x0 + scale - 3, y0 + scale - 3),
            radius=4,
            fill=AGENT_COLORS[agent_id],
            outline=(20, 20, 20),
        )
        draw.text((x0 + 5, y0 + 3), str(agent_id + 1), fill=(255, 255, 255))
    draw.rectangle((0, 0, 84, 20), fill=(255, 255, 255))
    draw.text((4, 3), f"step {frame.step}", fill=(0, 0, 0))
    return image


def save_episode_gif(
    city_map: CityMap,
    frames: list[Frame],
    output_path: str | Path,
    duration_ms: int = 120,
) -> None:
    if not frames:
        raise ValueError("No frames to visualize")
    images = [_render_frame(city_map, frame) for frame in frames]
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        output,
        save_all=True,
        append_images=images[1:],
        duration=duration_ms,
        loop=0,
    )


def save_trajectory_contact_sheet(
    city_map: CityMap,
    frames: list[Frame],
    output_path: str | Path,
) -> None:
    indices = sorted({0, len(frames) // 3, 2 * len(frames) // 3, len(frames) - 1})
    rendered = [_render_frame(city_map, frames[index], scale=12) for index in indices]
    frame_width, frame_height = rendered[0].size
    canvas = Image.new("RGB", (frame_width * 2, frame_height * 2), "white")
    for index, image in enumerate(rendered):
        canvas.paste(image, ((index % 2) * frame_width, (index // 2) * frame_height))
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output)
