import re
import logging
import requests
from urllib.parse import urlparse
from typing import Any, Dict, List, Optional, Tuple


FIGMA_API_BASE = "https://api.figma.com/v1"
logger = logging.getLogger("uxray.figma")


def extract_file_key(figma_url: str) -> str:
    """Extracts the Figma file key from a given Figma URL.

    Supports URLs like:
    - https://www.figma.com/file/<FILE_KEY>/...
    - https://www.figma.com/proto/<FILE_KEY>/...
    - https://www.figma.com/design/<FILE_KEY>/... (newer format)
    - https://www.figma.com/embed?embed_host=...&url=https%3A%2F%2Fwww.figma.com%2Ffile%2F<FILE_KEY>%2F...
    """
    if not figma_url:
        raise ValueError("Figma URL is empty")

    logger.info("figma: parsing URL for file key")
    parsed = urlparse(figma_url)
    path = parsed.path or ""

    # direct path variants
    match = re.search(r"/(file|proto|design)/([A-Za-z0-9]+)", path)
    if match:
        key = match.group(2)
        logger.info(f"figma: extracted key from path: {key}")
        return key

    # try query param embedded urls
    query = parsed.query or ""
    url_match = re.search(r"url=https?%3A%2F%2Fwww\.figma\.com%2F(file|proto|design)%2F([A-Za-z0-9]+)%2F", query)
    if url_match:
        key = url_match.group(2)
        logger.info(f"figma: extracted key from embedded URL: {key}")
        return key

    # last resort: bare path key-like segment
    match2 = re.search(r"/([A-Za-z0-9]{10,})", path)
    if match2:
        key = match2.group(1)
        logger.info(f"figma: extracted key from fallback segment: {key}")
        return key

    raise ValueError("Unable to extract Figma file key from URL")


def fetch_figma_file(file_key: str, api_key: str) -> Dict[str, Any]:
    """Fetch the file document JSON from Figma API."""
    if not file_key:
        raise ValueError("file_key is required")
    if not api_key:
        raise ValueError("api_key is required")

    url = f"{FIGMA_API_BASE}/files/{file_key}"
    headers = {
        "X-Figma-Token": api_key,
    }
    logger.info(f"figma: GET {url}")
    resp = requests.get(url, headers=headers, timeout=60)
    if resp.status_code != 200:
        try:
            detail = resp.json()
        except Exception:
            detail = {"message": resp.text}
        logger.error(f"figma: API error {resp.status_code}: {detail}")
        raise RuntimeError(f"Figma API error {resp.status_code}: {detail}")
    logger.info("figma: file JSON received")
    return resp.json()


def _rgba_to_hex(fill: Dict[str, Any]) -> str:
    """Convert a Figma fill color to HEX string."""
    if not isinstance(fill, dict):
        return "#000000"
    color = fill.get("color") or {}
    r = int(round(float(color.get("r", 0)) * 255))
    g = int(round(float(color.get("g", 0)) * 255))
    b = int(round(float(color.get("b", 0)) * 255))
    return f"#{r:02X}{g:02X}{b:02X}"


def _find_first_solid_fill(fills: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(fills, list):
        return None
    for f in fills:
        if isinstance(f, dict) and f.get("type") == "SOLID" and f.get("visible", True):
            return f
    return None


def _is_interactive_candidate(node: Dict[str, Any]) -> bool:
    name = (node.get("name") or "").lower()
    node_type = node.get("type") or ""
    text_content = (node.get("characters") or "").lower() if node_type == "TEXT" else ""
    keywords = (
        "button", "btn", "cta", "link", "anchor", "menu", "nav", "input", "field",
        "textfield", "textarea", "checkbox", "radio", "toggle", "switch", "submit",
        "login", "signup", "next", "back", "continue", "search"
    )
    if any(k in name for k in keywords):
        return True
    if any(k in text_content for k in keywords):
        return True
    if node_type in {"COMPONENT", "INSTANCE"}:
        return True
    return False


def _traverse(
    node: Dict[str, Any],
    path_stack: List[str],
    pages: List[Dict[str, Any]],
    frames: List[Dict[str, Any]],
    texts: List[Dict[str, Any]],
    interactive: List[Dict[str, Any]],
    current_page: Optional[str],
    current_frame: Optional[str],
):
    node_type = node.get("type")
    node_name = node.get("name") or node.get("id") or "Unnamed"

    # Track page/frame context
    if node_type == "CANVAS":  # page
        current_page = node_name
        pages.append({"page": current_page})
        logger.info(f"figma: entered page '{current_page}'")
    elif node_type in {"FRAME", "COMPONENT", "COMPONENT_SET", "GROUP"}:
        current_frame = node_name
        frames.append({"page": current_page, "frame": current_frame, "type": node_type})
        logger.debug(f"figma: found frame '{current_frame}' (type={node_type}) on page '{current_page}'")

    # TEXT nodes
    if node_type == "TEXT":
        style = node.get("style", {}) or {}
        fills = node.get("fills")
        solid = _find_first_solid_fill(fills)
        color_hex = _rgba_to_hex(solid) if solid else "#000000"
        texts.append({
            "page": current_page,
            "frame": current_frame,
            "name": node_name,
            "text": (node.get("characters") or "").strip(),
            "fontFamily": style.get("fontFamily"),
            "fontSize": style.get("fontSize"),
            "fontWeight": style.get("fontWeight"),
            "color": color_hex,
        })
        logger.debug(f"figma: text '{node_name}' captured on page '{current_page}' frame '{current_frame}'")

    # Interactive candidates
    if _is_interactive_candidate(node):
        interactive.append({
            "page": current_page,
            "frame": current_frame,
            "name": node_name,
            "type": node_type,
        })
        logger.debug(f"figma: interactive candidate '{node_name}' ({node_type}) on page '{current_page}' frame '{current_frame}'")

    # Traverse children
    for child in node.get("children", []) or []:
        _traverse(child, path_stack + [node_name], pages, frames, texts, interactive, current_page, current_frame)


def parse_figma_document(file_json: Dict[str, Any]) -> str:
    """Produce a concise, cleaned summary of pages, frames, text styles, and interactive components."""
    document = file_json.get("document") or {}
    pages: List[Dict[str, Any]] = []
    frames: List[Dict[str, Any]] = []
    texts: List[Dict[str, Any]] = []
    interactive: List[Dict[str, Any]] = []

    logger.info("figma: starting traversal")
    _traverse(document, [], pages, frames, texts, interactive, current_page=None, current_frame=None)
    logger.info(
        f"figma: traversal complete (pages={len(pages)}, frames={len(frames)}, texts={len(texts)}, interactive={len(interactive)})"
    )

    # Apply soft caps to keep token usage reasonable
    MAX_PAGES = 200
    MAX_FRAMES = 400
    MAX_TEXTS = 800
    MAX_INTERACTIVE = 400

    pages = pages[:MAX_PAGES]
    frames = frames[:MAX_FRAMES]
    texts = texts[:MAX_TEXTS]
    interactive = interactive[:MAX_INTERACTIVE]

    def line(s: str) -> str:
        return s + "\n"

    out: List[str] = []
    out.append("# Figma Prototype Summary\n\n")

    out.append("## Pages\n")
    if pages:
        for p in pages:
            out.append(f"- {p.get('page')}\n")
    else:
        out.append("- (none)\n")
    out.append("\n")

    out.append("## Frames\n")
    if frames:
        for f in frames:
            out.append(f"- [{f.get('type')}] {f.get('page')} › {f.get('frame')}\n")
    else:
        out.append("- (none)\n")
    out.append("\n")

    out.append("## Text Elements\n")
    if texts:
        for t in texts:
            text_preview = (t.get("text") or "").replace("\n", " ")
            if len(text_preview) > 100:
                text_preview = text_preview[:97] + "..."
            out.append(
                f"- {t.get('page')} › {t.get('frame')} › {t.get('name')} | \"{text_preview}\" | "
                f"font={t.get('fontFamily')} {t.get('fontSize')} weight={t.get('fontWeight')} color={t.get('color')}\n"
            )
    else:
        out.append("- (none)\n")
    out.append("\n")

    out.append("## Interactive Components (heuristic)\n")
    if interactive:
        for c in interactive:
            out.append(f"- {c.get('page')} › {c.get('frame')} › [{c.get('type')}] {c.get('name')}\n")
    else:
        out.append("- (none)\n")
    out.append("\n")

    # Truncation notes
    if len(pages) == MAX_PAGES:
        out.append("(truncated pages)\n")
    if len(frames) == MAX_FRAMES:
        out.append("(truncated frames)\n")
    if len(texts) == MAX_TEXTS:
        out.append("(truncated texts)\n")
    if len(interactive) == MAX_INTERACTIVE:
        out.append("(truncated interactive components)\n")

    return "".join(out)


