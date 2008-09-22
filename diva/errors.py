# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Error handling utilities."""

import logging
import sys
import traceback

from diva import app
from diva.core import register_filter
from diva.http import abort
from diva.mail import send_mail, smtp_configured
from diva.templating import output, render, serialize
from diva.util import parse_bool
from genshi.core import Stream
from genshi.template import TemplateNotFound
from webob.exc import HTTPException

__all__ = ['error']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.errors')


@output('error.html')
def error(request, response, exc_info, safe=False):
    """Display friendly error pages.
    
    :param request: the HTTP request
    :param response: the HTTP response
    :param exc_info: the exception type, value, and traceback as a tuple
    :param safe: whether the error page should exclude the layout template
    """
    data = dict(error=exc_info[1], safe=safe)
    try:
        return render('error/%s.html' % response.status_int, **data)
    except TemplateNotFound, e:
        return render(**data)


@register_filter('error-handling')
def error_filter(request, response, chain):
    debug_enabled = parse_bool(app.config.get('debug'))
    try:
        try:
            retval = chain.next()(request, response, chain)
            if debug_enabled and 'debug' in request.GET:
                from diva.debugging import debug
                try:
                    return serialize(debug(request, response))
                except:
                    return serialize(debug(request, response, safe=True))
            return retval

        except Exception, e:
            if isinstance(e, HTTPException) or \
                    'diva.testing' in request.environ:
                raise
            exc_info = sys.exc_info()
            log.exception(e)
            try:
                if debug_enabled and 'diva.debugging' not in request.environ:
                    try:
                        from diva.debugging import debug
                        output = debug(request, response, exc_info)
                        if isinstance(output, Stream):
                            try:
                                output = serialize(output)
                            except:
                                stream = debug(request, response, exc_info,
                                               safe=True)
                                output = serialize(stream)
                        return output
                    except:
                        log.error('Error occurred when trying to generate '
                                  'debug page', exc_info=True)
            finally:
                _send_error_mail(exc_info, request.environ)
            abort(500)

    except HTTPException, e:
        response.status_int = e.code
        response.headers.update(e.headers)
        if e.code in (204, 304):
            # When there's no content, there should be no content-type
            del response.headers['content-type']
        if e.code < 400:
            return []
        return _render_error_page(request, response)


def _render_error_page(request, response):
    exc_info = sys.exc_info()
    try:
        return serialize(error(request, response, exc_info))
    except:
        return serialize(error(request, response, exc_info, safe=True))


def _send_error_mail(exc_info, environ):
    recipients = app.config.get('error_email_to')
    if not recipients or not smtp_configured():
        log.warn('"error_email_to" or SMTP not configured, not sending '
                 'error mail')
        return
    recipients = [a.strip() for a in recipients.split(',')]

    request = app.ctxt.request

    lines = []
    lines += ['URL: %s' % request.url, '', '']
    lines += ['Traceback:', '']
    lines += traceback.format_tb(exc_info[2])
    lines += ['', '']
    lines += ['Environment:', '']
    for key in sorted(environ.keys()):
        lines += ['%s = %r' % (key, environ[key])]
    text = '\n'.join(lines)

    try:
        send_mail('[%(host)s] %(type)s: %(value)s' % {
            'host': request.host,
            'type': exc_info[0].__name__,
            'value': exc_info[1]
        }, text, recipients)
    except Exception, e:
        log.exception(e)
