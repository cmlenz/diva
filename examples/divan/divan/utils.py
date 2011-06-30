# -*- coding: utf-8 -*-

from hashlib import md5
import logging

from genshi import escape, HTML
from genshi.filters import HTMLSanitizer

log = logging.getLogger('divan.utils')


def gravatar_hash(email):
    return md5(email.strip().lower()).hexdigest()


def to_xhtml(text):
    if text is None:
        text = ''
    try:
        from markdown2 import markdown
    except ImportError:
        log.warning('markdown2 import failed', exc_info=True)
        return HTML(escape(text))
    else:
        return HTML(markdown(text, html4tags=True)) | HTMLSanitizer()
