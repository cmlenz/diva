# -*- coding: utf-8 -*-
#
# Copyright (C) 2009 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Simple cookie-based session storage."""

from base64 import b64decode, b64encode
try:
    from hashlib import sha1
except ImportError:
    from sha import new as sha1
import hmac
try:
    import simplejson as json
except ImportError:
    import json
import logging
import sys

from diva import app
from diva.core import register_filter
from diva.util import hex_digest

__all__ = ['delete', 'get', 'set']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.session')


def clear():
    """Delete all entries from the current session."""
    log.debug('Clearing session')
    app.ctxt.session.clear()


def delete(key):
    """Delete an entry from the current session.
    
    :param key: the key of the entry to delete
    :type key: basestring
    """
    log.debug('Delete session value with key %r', key)
    if key in app.ctxt.session:
        del app.ctxt.session[key]


def get(key, default=None):
    """Retrieve the value of a session entry.
    
    :param key: the key of the session entry
    :type key: basestring
    """
    log.debug('Retrieve session value with key %r', key)
    return app.ctxt.session.get(key, default)


def set(key, value):
    """Add a session entry or update its value.
    
    :param key: the key of the session entry
    :param value: the value to store in the session
    """
    log.debug('Store session value %r under key %r', value, key)
    app.ctxt.session[key] = value


def encode(session, secret):
    """Encode the given session dictionary and sign it with the specified
    secret.
    
    >>> cookie = encode({'name': 'John'}, 'secretkey')
    >>> data = decode(cookie, 'secretkey')
    >>> data['name']
    'John'
    
    :param session: the session data
    :type session: dict
    :param secret: the secret key
    :type secret: str
    :return: the encoded session data, or an empty string if encoding failed
    :rtype: str
    """
    try:
        jsonstr = json.dumps(session, ensure_ascii=False,
                             separators=(',', ':')).encode('utf-8')
        digest = hmac.new(secret, jsonstr, sha1).digest()[:16]
        return b64encode(jsonstr + digest)
    except Exception:
        log.warn('Could not encode session cookie', exc_info=True)
        return ''


def decode(cookie, secret):
    """Decode the given session cookie.
    
    :param session: the session data
    :type session: dict
    :param secret: the secret key
    :type secret: str
    :return: the decoded session data, or an empty dictionary if decoding
             failed
    :rtype: str
    """
    try:
        data = b64decode(cookie)
    except Exception, e:
        log.warn('Could not decode session cookie', exc_info=True)
    else:
        jsonstr, digest = data[:-16], data[-16:]
        if hmac.new(secret, jsonstr, sha1).digest()[:16] == digest:
            return json.loads(jsonstr)
        else:
            log.warn('Session cookie %r has been tampered with', data)
    return {}


@register_filter('session')
def session_filter(request, response, chain):
    """Request filter that makes cookie-based session storage available to
    the application.
    
    If this filter is enabled, a dictionary object will be stored in the
    application context (`app.ctxt.session`). If changes to this dictionary
    are detected, it is stored in the session cookie in the response.
    """
    secret = app.config.get('session_secret')
    cookie_name = app.config.get('session_cookie_name', 'session')
    attrs = {
        'max_age': app.config.get('session_max_age', 360),
        'path': app.config.get('session_cookie_path', '/'),
        'domain': app.config.get('session_cookie_domain'),
    }
    if sys.version_info >= (2, 6):
        attrs['httponly'] = True

    cookie = request.cookies.get(cookie_name, '')
    if cookie and secret is not None:
        session = decode(cookie, secret=secret)
    else:
        session = {}
    app.ctxt.session = session.copy()

    try:
        return chain.next()(request, response, chain)
    finally:
        new_session = app.ctxt.session
        if new_session != session:
            if not new_session:
                response.delete_cookie(cookie_name)
            elif secret:
                cookie = encode(new_session, secret=secret)
                response.set_cookie(cookie_name, cookie, **attrs)
            else:
                log.warn('session_secret option required for session support')
