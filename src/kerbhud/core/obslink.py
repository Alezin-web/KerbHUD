"""Link de OBS (Browser Source), sem Qt: servidor local que entrega os módulos do overlay como imagens transparentes.

Como funciona: o app desenha cada módulo pedido pelo OBS numa imagem PNG transparente (no mesmo desenho da tela) e
guarda o quadro mais recente aqui (`FrameStore`). Um servidor HTTP mínimo, só no próprio PC (127.0.0.1), entrega:
* `/`              — página com os links (para copiar);
* `/m/<módulo>`    — um módulo sozinho (a página busca os quadros sem parar);
* `/overlay`       — todos os módulos visíveis, cada um na posição da tela (fonte do OBS do tamanho da tela);
* `/frame/<módulo>.png` e `/layout.json` — o que as páginas acima usam.
Só desenha os módulos que alguma página pediu nos últimos segundos (OBS fechado = custo zero).
"""
from __future__ import annotations

import json
import sys
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Optional
from urllib.parse import unquote, urlparse

DEFAULT_PORT = 8765
PORT_RANGE = (1024, 65535)
FPS_CHOICES = (15, 20, 30, 60)
DEFAULT_FPS = 30
INTEREST_S = 3.0  # módulo pedido há menos que isso continua sendo desenhado
HOST = "127.0.0.1"  # só o próprio PC (o OBS roda na mesma máquina)

# PNG transparente de 1x1 (quando ainda não há quadro)
BLANK_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154785e"
    "6360606060000000050001196903cf0000000049454e44ae426082")


@dataclass(frozen=True)
class ObsOpts:
    enabled: bool = False
    port: int = DEFAULT_PORT
    fps: int = DEFAULT_FPS
    hide_screen: bool = False  # esconder o overlay na minha tela (aparece só no OBS)


def get_obs_options(settings: dict) -> ObsOpts:
    s = settings if isinstance(settings, dict) else {}
    try:
        port = int(s.get("obs_port", DEFAULT_PORT))
    except (TypeError, ValueError):
        port = DEFAULT_PORT
    if not PORT_RANGE[0] <= port <= PORT_RANGE[1]:
        port = DEFAULT_PORT
    try:
        fps = int(s.get("obs_fps", DEFAULT_FPS))
    except (TypeError, ValueError):
        fps = DEFAULT_FPS
    fps = fps if fps in FPS_CHOICES else DEFAULT_FPS
    return ObsOpts(s.get("obs_enabled") is True, port, fps, s.get("obs_hide_screen") is True)


def base_url(port: int) -> str:
    return f"http://localhost:{port}"


def module_url(port: int, mid: str) -> str:
    return f"{base_url(port)}/m/{mid}"


def overlay_url(port: int) -> str:
    return f"{base_url(port)}/overlay"


class Interest:
    """Quais módulos alguma página pediu recentemente (o app só desenha esses)."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()

    def touch(self, mid: str) -> None:
        with self._lock:
            self._seen[mid] = self._clock()

    def active(self) -> list[str]:
        now = self._clock()
        with self._lock:
            return sorted(m for m, t in self._seen.items() if now - t <= INTEREST_S)


class FrameStore:
    """Último quadro de cada módulo + o mapa do overlay completo (trocados pelo app, lidos pelo servidor)."""

    def __init__(self) -> None:
        self._frames: dict[str, bytes] = {}
        self._ver: dict[str, int] = {}
        self._layout: dict = {"width": 1920, "height": 1080, "modules": []}
        self._lock = threading.Lock()

    def put(self, mid: str, png: bytes) -> None:
        with self._lock:
            if self._frames.get(mid) is png:
                return
            self._frames[mid] = png
            self._ver[mid] = self._ver.get(mid, 0) + 1

    def etag(self, mid: str) -> str:
        """Muda a cada quadro novo: o navegador pergunta "mudou?" e, se não mudou, nem baixa nem redesenha."""
        with self._lock:
            return f'"{mid}-{self._ver.get(mid, 0)}"'

    def get(self, mid: str) -> bytes:
        with self._lock:
            return self._frames.get(mid, BLANK_PNG)

    def set_layout(self, layout: dict) -> None:
        with self._lock:
            self._layout = layout

    def layout(self) -> dict:
        with self._lock:
            return dict(self._layout)


def overlay_layout(screen_w: int, screen_h: int, rects: dict) -> dict:
    """Mapa do /overlay: tamanho da tela e, para cada módulo, x/y/largura/altura em px (relativos à tela)."""
    mods = [{"id": mid, "x": int(x), "y": int(y), "w": int(w), "h": int(h)} for mid, (x, y, w, h) in sorted(rects.items())]
    return {"width": int(screen_w), "height": int(screen_h), "modules": mods}


# ---- páginas ------------------------------------------------------------- #
_CSS = ("html,body{margin:0;padding:0;background:transparent;overflow:hidden}"
        "img{display:block;position:absolute;image-rendering:auto}")

# Busca o próximo quadro só depois que o anterior chegou (sem acumular pedidos); troca a imagem sem piscar.
_JS_LOOP = """
function loop(img, id, fps){
  var wait = 1000 / fps, busy = false, tag = '';
  function again(t0){ busy = false; setTimeout(next, Math.max(0, wait - (performance.now() - t0))); }
  function next(){
    if (busy) return; busy = true;
    var t0 = performance.now();
    fetch('/frame/' + id + '.png', {cache: 'no-store', headers: tag ? {'If-None-Match': tag} : {}})
      .then(function(r){
        if (r.status === 304) { again(t0); return null; }  // quadro igual: nada a baixar nem redesenhar
        tag = r.headers.get('ETag') || '';
        return r.blob();
      })
      .then(function(b){
        if (!b) return;
        var u = URL.createObjectURL(b), pre = new Image();
        pre.onload = function(){ var old = img.src; img.src = u; if (old.indexOf('blob:') === 0) URL.revokeObjectURL(old);
          again(t0); };
        pre.onerror = function(){ busy = false; setTimeout(next, 500); };
        pre.src = u;
      })
      .catch(function(){ busy = false; setTimeout(next, 1000); });
  }
  next();
}
"""


def module_page(mid: str, fps: int) -> str:
    return ("<!doctype html><html><head><meta charset='utf-8'><title>KerbHUD - " + mid + "</title><style>" + _CSS +
            "img{left:0;top:0}</style></head><body><img id='m' alt=''><script>" + _JS_LOOP +
            f"loop(document.getElementById('m'), {json.dumps(mid)}, {int(fps)});</script></body></html>")


def overlay_page(fps: int) -> str:
    """Todos os módulos visíveis, cada um na sua posição (a página relê o mapa a cada 2 s: mudou o layout, acompanha)."""
    return ("<!doctype html><html><head><meta charset='utf-8'><title>KerbHUD - overlay</title><style>" + _CSS +
            "</style></head><body><script>" + _JS_LOOP + """
var shown = {};
function sync(){
  fetch('/layout.json?t=' + Date.now(), {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(L){
    var keep = {};
    L.modules.forEach(function(m){
      keep[m.id] = 1;
      var img = shown[m.id];
      if (!img){ img = document.createElement('img'); img.alt = ''; document.body.appendChild(img); shown[m.id] = img;
        loop(img, m.id, """ + str(int(fps)) + """); }
      img.style.left = m.x + 'px'; img.style.top = m.y + 'px'; img.style.width = m.w + 'px'; img.style.height = m.h + 'px';
    });
    Object.keys(shown).forEach(function(id){ if (!keep[id]){ shown[id].remove(); delete shown[id]; } });
  }).catch(function(){}).then(function(){ setTimeout(sync, 2000); });
}
sync();
</script></body></html>""")


def index_page(port: int, modules: list, titles: dict, lang_en: bool = False) -> str:
    t = (lambda pt, en: en if lang_en else pt)  # noqa: E731
    rows = "".join(
        f"<tr><td>{titles.get(m, m)}</td><td><a href='/m/{m}'>{module_url(port, m)}</a></td></tr>" for m in modules)
    return ("<!doctype html><html><head><meta charset='utf-8'><title>KerbHUD - OBS</title><style>"
            "body{background:#121216;color:#f4f4f5;font:15px Segoe UI,Arial,sans-serif;margin:24px}"
            "a{color:#7cc4ff}td{padding:4px 14px 4px 0}h1{font-size:20px;border-top:3px solid #e10600;padding-top:8px}"
            "code{background:#1a1a20;padding:2px 6px;border-radius:4px}</style></head><body>"
            f"<h1>KerbHUD — {t('Link de OBS (Browser Source)', 'OBS link (Browser Source)')}</h1>"
            f"<p>{t('No OBS: Fonte → Navegador → cole o link. Fundo transparente já vem pronto.', 'In OBS: Source → Browser → paste the link. The background is already transparent.')}</p>"
            f"<p><b>{t('Overlay inteiro', 'Whole overlay')}</b>: <a href='/overlay'>{overlay_url(port)}</a> "
            f"({t('use o tamanho da sua tela, ex.: 1920 x 1080', 'use your screen size, e.g. 1920 x 1080')})</p>"
            f"<table>{rows}</table></body></html>")


# ---- servidor ------------------------------------------------------------ #
def route(path: str, frames: FrameStore, interest: Interest, fps: int, port: int, modules: list, titles: dict,
          lang_en: bool = False) -> tuple[int, str, bytes]:
    """(status, tipo, corpo) para um caminho. Separado do servidor para dar para testar sem rede."""
    p = unquote(urlparse(path).path).rstrip("/") or "/"
    html = "text/html; charset=utf-8"
    if p == "/":
        return 200, html, index_page(port, modules, titles, lang_en).encode("utf-8")
    if p == "/overlay":
        for m in frames.layout().get("modules", []):
            interest.touch(m["id"])
        return 200, html, overlay_page(fps).encode("utf-8")
    if p == "/layout.json":
        lay = frames.layout()
        for m in lay.get("modules", []):
            interest.touch(m["id"])  # o /overlay continua pedindo os módulos que estão no mapa
        return 200, "application/json", json.dumps(lay).encode("utf-8")
    if p.startswith("/m/"):
        mid = p[3:]
        if mid in modules:
            interest.touch(mid)
            return 200, html, module_page(mid, fps).encode("utf-8")
    if p.startswith("/frame/") and p.endswith(".png"):
        mid = p[len("/frame/"):-4]
        if mid in modules:
            interest.touch(mid)
            return 200, "image/png", frames.get(mid)
    return 404, "text/plain; charset=utf-8", b"not found"


class _Server(ThreadingHTTPServer):
    # No Windows, SO_REUSEADDR deixa DOIS programas abrirem a mesma porta (o segundo "rouba" as conexões): lá não usamos.
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


class ObsServer:
    """Servidor HTTP numa thread própria (só 127.0.0.1). `start()` devolve None se deu certo ou o texto do erro."""

    def __init__(self, frames: FrameStore, interest: Interest, modules: list, titles: dict,
                 fps: Callable[[], int], lang_en: bool = False) -> None:
        self.frames, self.interest, self.modules, self.titles = frames, interest, list(modules), dict(titles)
        self._fps, self.lang_en = fps, lang_en
        self._srv: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self.port: Optional[int] = None

    @property
    def running(self) -> bool:
        return self._srv is not None

    def start(self, port: int) -> Optional[str]:
        self.stop()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                p = urlparse(self.path).path
                if p.startswith("/frame/") and p.endswith(".png"):
                    mid = unquote(p[len("/frame/"):-4])
                    if mid in owner.modules:
                        tag = owner.frames.etag(mid)
                        owner.interest.touch(mid)
                        if self.headers.get("If-None-Match") == tag:
                            self.send_response(304)
                            self.send_header("ETag", tag)
                            self.send_header("Cache-Control", "no-store")
                            self.end_headers()
                            return
                        self._etag = tag
                status, ctype, body = route(self.path, owner.frames, owner.interest, owner._fps(), owner.port or port,
                                            owner.modules, owner.titles, owner.lang_en)
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Expose-Headers", "ETag")
                if getattr(self, "_etag", None):
                    self.send_header("ETag", self._etag)
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *_a):  # sem log no console a cada quadro
                pass
        try:
            srv = _Server((HOST, port), Handler)
        except OSError as exc:
            return str(exc)
        srv.daemon_threads = True
        self._srv, self.port = srv, port
        self._thread = threading.Thread(target=srv.serve_forever, name="kerbhud-obs", daemon=True)
        self._thread.start()
        return None

    def stop(self) -> None:
        srv, self._srv = self._srv, None
        if srv is not None:
            srv.shutdown()
            srv.server_close()
        self._thread = None
        self.port = None


def overlay_rects(geoms: dict, screens: list, ref) -> tuple[int, int, dict]:
    """Posições do /overlay: cada janela (x, y, largura, altura na área de trabalho do Windows) vira px relativos ao
    monitor onde ela está, na escala do monitor de referência (o do overlay). `screens` são ScreenInfo."""
    if ref is None:
        return 1920, 1080, {}
    out = {}
    for mid, (x, y, w, h) in geoms.items():
        cx, cy = x + w / 2, y + h / 2
        scr = next((s for s in screens if s.x <= cx < s.x + s.w and s.y <= cy < s.y + s.h), ref)
        kx, ky = ref.w / max(scr.w, 1), ref.h / max(scr.h, 1)
        out[mid] = ((x - scr.x) * kx, (y - scr.y) * ky, w * kx, h * ky)
    return ref.w, ref.h, out
