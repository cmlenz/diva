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
from diva.http import abort
from diva.i18n import gettext
from diva.mail import send_mail, smtp_configured
from diva.templating import output, render, serialize
from diva.utils import parse_bool
from genshi.core import Stream
from genshi.template import TemplateNotFound
from webob.exc import HTTPException

__all__ = ['error']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.errors')

@output('error.html')
def error(request, response, exc_info):
    """Display friendly error pages.
    
    :param request: the HTTP request
    :param response: the HTTP response
    :param exc_info: the exception type, value, and traceback as a tuple
    """
    try:
        return render('error/%s.html' % response.status_int, error=exc_info[1])
    except TemplateNotFound, e:
        return render(error=exc_info[1])

def error_filter(request, response, chain):
    debug_enabled = parse_bool(app.config.get('debug'))
    try:
        try:
            retval = chain.next()(request, response, chain)
            if debug_enabled and 'debug' in request.GET:
                from diva.debugging import debug
                return serialize(Stream(list(debug(request, response))))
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
                        if not isinstance(output, Stream):
                            return output
                        return serialize(Stream(list(output)))
                    except:
                        log.error('Error occurred when trying to generate '
                                  'debug page', exc_info=True)
            finally:
                _send_error_mail(exc_info, request.environ)
            abort(500)

    except HTTPException, e:
        response.status_int = e.code
        response.headers = e.headers
        if e.code >= 400:
            return serialize(error(request, response, sys.exc_info()))
        else:
            return []

def _send_error_mail(exc_info, environ):
    from_address = app.config.get('error_email_from')
    if not from_address or not smtp_configured():
        log.warn('"error_email_from" or SMTP not configured, not sending '
                 'error mail')
        return

    request = app.ctxt.request

    lines = []
    lines += [gettext('URL: %(url)s', url=request.url), '', '']
    lines += [gettext('Traceback:'), '']
    lines += traceback.format_tb(exc_info[2])
    lines += ['', '']
    lines += [gettext('Environment:'), '']
    for key in sorted(environ.keys()):
        lines += ['%s = %r' % (key, environ[key])]
    text = '\n'.join(lines)

    try:
        send_mail(gettext('[%(host)s] %(type)s: %(value)s',
                          host=request.host, type=exc_info[0].__name__,
                          value=exc_info[1]), text, from_address)
    except Exception, e:
        log.exception(e)
