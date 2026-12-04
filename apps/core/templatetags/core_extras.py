import os

from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def static_v(path):
    """URL aset statis dengan cache-buster saat DEBUG.

    Di production ``{% static %}`` memakai nama file ber-hash, sehingga URL
    berubah setiap isi file berubah. Di DEBUG nama file tidak ber-hash dan
    browser bisa terus memakai salinan lama; mtime file ditambahkan sebagai
    query string agar perubahan JS/CSS langsung terambil.
    """
    url = static(path)
    if not settings.DEBUG:
        return url

    found = finders.find(path)
    if not found:
        return url
    try:
        return f"{url}?v={int(os.path.getmtime(found))}"
    except OSError:
        return url


@register.filter
def get_item(dictionary, key):
    if dictionary is None:
        return None
    try:
        return dictionary.get(key)
    except Exception:
        return None
