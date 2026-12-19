import shutil

import pytest

from mapa_fornecedores.presentation.interactive_graph import graph_svg, sanitize_svg


def test_svg_removes_active_content_and_external_references():
    svg = sanitize_svg("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" onload="bad()">
        <script>bad()</script><foreignObject><div>bad</div></foreignObject>
        <image href="https://example.invalid/tracking.png"/>
        <text x="5" y="15" onclick="bad()">Fornecedor &amp; Cia</text></svg>""")
    assert "Fornecedor &amp; Cia" in svg
    assert all(
        word not in svg for word in ["script", "foreignObject", "image", "onload", "onclick", "https:"]
    )


def test_graph_svg_preserves_valid_map_and_escapes_label_text():
    if not shutil.which("dot"):
        pytest.skip("Graphviz disponível pelo Devbox")
    svg = graph_svg('digraph mapa { a [label="Fornecedor <teste> & Cia"]; a -> b; }')
    assert "&lt;teste&gt; &amp; Cia" in svg
    assert "viewBox" in svg and "a-&gt;b" in svg
