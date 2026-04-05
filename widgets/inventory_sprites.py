"""inventory_sprites.py

Responsabilidad: lógica de inventario desacoplada de la pantalla (mapeo de iconos, tooltip,
                   ayuda de paginación/áreas de slots). Mantener esta capa sin dependencias Kivy pesadas
                   cuando sea posible.
"""
from typing import Dict, Tuple, List
import os

ICON_MAP: Dict[str, str] = {
    'arma': 'assets/images/sword.png',
    'grimorio': 'assets/images/grimoire.png',
    'casco': 'assets/images/helmet.png',
    'pechera': 'assets/images/chest.png',
    'leggins': 'assets/images/leggins.png',
    'botas': 'assets/images/boots.png',
    'brazalete': 'assets/images/brazalet.png',
    'collar': 'assets/images/necklace.png',
    'pulsera': 'assets/images/pulsera.png',
    'pendientes': 'assets/images/pendants.png',
    'objeto': 'assets/images/item.png',
    'item': 'assets/images/item.png',
}

def map_icon(tipo: str) -> str:
    t = (tipo or '').strip().lower()
    if t == 'grimorios':
        t = 'grimorio'
    return ICON_MAP.get(t, ICON_MAP['objeto'])

def paginate(total_items: int, cols: int, rows: int) -> int:
    if cols <= 0 or rows <= 0:
        return 1
    per_page = cols * rows
    pages = (max(0, total_items) + per_page - 1) // per_page
    return max(1, pages)

def slot_area_to_pixels(container_size: Tuple[int, int], image_rect: Tuple[int, int, int, int], area_frac: Tuple[float, float, float, float]) -> Tuple[int,int,int,int]:
    """Convierte (x,y,w,h) relativos (0..1) a pixeles dentro del rectángulo de imagen escalada."""
    _, _ = container_size  # reservado para futuros cálculos
    bx, by, bw, bh = image_rect
    sx, sy, sw, sh = area_frac
    return int(bx + sx*bw), int(by + sy*bh), int(sw*bw), int(sh*bh)
