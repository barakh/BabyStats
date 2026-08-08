import functools
import os

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")

@functools.lru_cache(maxsize=8)
def _load_template(name):
    with open(os.path.join(TEMPLATES_DIR, name), "r", encoding="utf-8") as f:
        return f.read()

def render_template(name, **context):
    html = _load_template(name)
    for key, value in context.items():
        html = html.replace(f"__{key.upper()}__", str(value))
    return html
