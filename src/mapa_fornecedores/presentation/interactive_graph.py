"""SVG Graphviz local com navegação no próprio quadro, sem serviços externos."""

import shutil
import subprocess
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

ASSETS = Path(__file__).with_name("assets")
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
SVG_TAGS = {"svg", "g", "path", "polygon", "polyline", "line", "ellipse", "rect", "text", "tspan", "title"}
SVG_ATTRIBUTES = {
    "id",
    "viewBox",
    "width",
    "height",
    "version",
    "preserveAspectRatio",
    "transform",
    "fill",
    "stroke",
    "stroke-width",
    "stroke-dasharray",
    "stroke-linecap",
    "stroke-linejoin",
    "d",
    "points",
    "x",
    "y",
    "cx",
    "cy",
    "rx",
    "ry",
    "font-family",
    "font-size",
    "font-weight",
    "font-style",
    "text-anchor",
    "class",
    "opacity",
    "fill-opacity",
    "stroke-opacity",
}


def sanitize_svg(content: str) -> str:
    root = ET.fromstring(content)
    if root.tag != f"{{{SVG_NAMESPACE}}}svg":
        raise ValueError("Graphviz não retornou um SVG válido")
    for parent in root.iter():
        for child in list(parent):
            if child.tag.removeprefix(f"{{{SVG_NAMESPACE}}}") not in SVG_TAGS:
                parent.remove(child)
        for attribute in list(parent.attrib):
            if attribute not in SVG_ATTRIBUTES:
                del parent.attrib[attribute]
    ET.register_namespace("", SVG_NAMESPACE)
    return ET.tostring(root, encoding="unicode")


@lru_cache(maxsize=32)
def graph_svg(source: str) -> str:
    result = subprocess.run(
        ["dot", "-Tsvg"], input=source, capture_output=True, text=True, check=True, timeout=15
    )
    return sanitize_svg(result.stdout)


@lru_cache(maxsize=1)
def _component():
    from streamlit.components.v2 import component

    return component(
        "mapa_relacoes_interativo",
        html=(ASSETS / "graph_viewer.html").read_text(),
        css=(ASSETS / "graph_viewer.css").read_text(),
        js=(ASSETS / "graph_viewer.js").read_text(),
    )


def render_graph(source: str, key: str):
    import streamlit as st

    if not shutil.which("dot"):
        st.graphviz_chart(source, width="stretch")
        st.caption("Para navegar pelo mapa com o mouse, inicie pelo Devbox, que inclui Graphviz.")
        return
    _component()(data={"svg": graph_svg(source)}, key=key, height=610, width="stretch")
