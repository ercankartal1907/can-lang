"""HTTP istemcisi (2.8.5, karar 0109): `web_al(adres)`. Yalnızca network.connect izniyle çalışır.

Güvenlik: yalnızca http ve https; adreste kullanıcı adı/parola yok; en çok 3 yönlendirme; 10 saniye zaman aşımı;
yanıt en çok 1 MB; yalnızca metin (UTF-8) döner. network.connect izni bilgisayarın erişebildiği her adrese (yerel ağ dahil) bağlanmayı açar:
programa bu izni yalnızca güvendiğin programlarda ver."""
from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request

MAX_BYTES = 1_000_000
TIMEOUT = 10


class NetError(Exception):
    pass


class _Redirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 3

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme not in ("http", "https"):
            raise NetError("Yönlendirme http/https dışına gidiyor.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_get(url: str, opener=None) -> str:
    return _istek(url, None, opener)


def http_post(url: str, body: str, opener=None) -> str:
    """POST (2.19.0, karar 0127): gövde UTF-8 metin; içerik türü JSON gibi görünüyorsa application/json, değilse text/plain."""
    if not isinstance(body, str) or len(body.encode("utf-8")) > MAX_BYTES:
        raise NetError("Gövde metin olmalı ve 1 MB'ı geçmemeli.")
    return _istek(url, body.encode("utf-8"), opener)


def _istek(url, data, opener):
    if not isinstance(url, str) or len(url) > 2000:
        raise NetError("Adres metin olmalı ve 2000 karakteri geçmemeli.")
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise NetError("Adres http:// ya da https:// ile başlamalı.")
    if parts.username or parts.password:
        raise NetError("Adreste kullanıcı adı/parola olamaz.")
    headers = {"User-Agent": "CAN-web_al", "Accept": "text/*,application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json" if data.lstrip()[:1] in (b"{", b"[") else "text/plain; charset=utf-8"
    request = urllib.request.Request(url, data=data, headers=headers)
    try:
        opener = opener or urllib.request.build_opener(_Redirects)
        with opener.open(request, timeout=TIMEOUT) as response:
            data = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise NetError(f"Sunucu {exc.code} döndürdü.") from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise NetError(f"Bağlanılamadı: {getattr(exc, 'reason', exc)}") from exc
    if len(data) > MAX_BYTES:
        raise NetError("Yanıt 1 MB sınırını aşıyor.")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise NetError("Yanıt UTF-8 metin değil.") from exc
