# -*- coding: utf-8 -*-
#
# Copyright (C) 2007 Edgewall Software
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution. The terms
# are also available at http://webapp.edgewall.org/wiki/License.
#
# This software consists of voluntary contributions made by many
# individuals. For the exact contribution history, see the revision
# history and logs, available at http://webapp.edgewall.org/log/.

"""Various objects and functions for working with HTTP exchanges."""

from calendar import timegm
from datetime import datetime, timedelta
from email.Utils import formatdate
import logging

from paste.httpexceptions import *
from paste.registry import StackedObjectProxy

from webapp.utils import decorator

__all__ = ['caching', 'match', 'request', 'response', 'redirect_to']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.http')

request = StackedObjectProxy(None, name='Request')
"""The current HTTP request."""

response = StackedObjectProxy(None, name='Response')
"""The current HTTP response."""

filters = StackedObjectProxy([], name='Request filters')
"""The current list of request filters."""

def abort(status, message='', headers=None):
    """Aborts the request immediately by raising an HTTP exception corresponding
    to the specified status code.
    
    >>> abort(404)
    Traceback (most recent call last):
      ...
    HTTPNotFound: 404 Not Found
    The resource could not be found.
    <BLANKLINE>
    <BLANKLINE>
    
    >>> abort(301, headers=[('Location', '/login')])
    Traceback (most recent call last):
      ...
    HTTPMovedPermanently: 301 Moved Permanently
    The resource has been moved to
    /login
    <BLANKLINE>
    
    :param status: the HTTP status code
    :param message: an optional message to be displayed to the user (for example
                    on the error page)
    :param headers: a list of ``(name, value)`` tuples that define any headers
                    that should be included with the response
    """
    log.debug('Abort with status %d', status)
    raise get_exception(status)('', headers, message)

def _add_caching_headers(max_age=None, vary_on=None, **options):
    status = response.status_code
    if status < 200 or status >= 300:
        # Caching headers only for success status codes
        return

    headers = response.headers
    if 'Cache-Control' not in headers:
        params = []
        for name, value in options.items():
            name.replace('_', '-')
            if value is True:
                params.append(name)
        if max_age is not None:
            params.append('max-age=%d' % max_age)
        if params:
            headers['Cache-Control'] = '; '.join(params)

    if max_age is not None and 'Expires' not in headers:
        now = datetime.utcnow()
        expires = now + timedelta(0, max_age)
        headers['Expires'] = expires.strftime('%a, %d %b %Y %H:%M:%S GMT')

    if vary_on and 'Vary' not in headers:
        headers['Vary'] = ','.join(vary_on)

def caching(max_age=None, vary_on=None, **options):
    """Controller decorator that allows controlling HTTP headers related to
    caching.
    
    :param max_age: the maximum number of seconds the output should be cached
    :param vary_on: a list of HTTP header names that should be taken into
                    account by cache
    :keyword options: any additional keyword arguments are added to the
                      "Cache-Control" header of the response if they have a
                      truth value; for example, ``must_revalidate=1`` would add
                      the "must-revalidate" flag to the header
    """
    def decorate(func):
        @decorator(func)
        def wrapper(*args, **kwargs):
            __traceback_hide__ = True
            retval = func(*args, **kwargs)
            _add_caching_headers(max_age=max_age, vary_on=vary_on, **options)
            return retval
        return wrapper
    return decorate

def match(etag=None, last_modified=None):
    """Checks the current request for conditional GET semantics based on the
    "If-Modified-Since" and/or "If-None-Match" headers.
    
    If the request includes one of those headers, and their value matches the
    given parameters, a "204 Not Modified" response is sent. Otherwise, the
    headers "Last-Modified" and/or "ETag" are headers are added to the response.
    
    :param etag: the entity tag value
    :param last_modified: the last modification date (either as a ``datetime``
                          object or as a numeric timestamp)
    """
    if response.status_code < 200 or response.status_code >= 300:
        # Only fo the matching for success codes
        return
    if etag is not None:
        response.headers['ETag'] = etag
        if etag == request.headers.get('If-None-Match'):
            abort(204)
    if last_modified is not None:
        if isinstance(last_modified, datetime):
            last_modified = timegm(last_modified.timetuple())
        string = formatdate(last_modified, False, True)
        resonse.headers['Last-Modified'] = last_modified
        if string == request.headers.get('If-Modified-Since'):
            abort(204)

def caching_filter(request, response, chain):
    try:
        return chain.next()(request, response, chain)
    finally:
        _add_caching_headers(max_age=0)
