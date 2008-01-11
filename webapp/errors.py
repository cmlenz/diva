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

"""Error handling utilities."""

import logging
import sys

from genshi.core import Stream
from genshi.template import TemplateNotFound
from paste.exceptions import collector, formatter
from paste.httpexceptions import HTTPException
from paste.request import construct_url

from webapp import app
from webapp.http import abort
from webapp.i18n import _
from webapp.mail import send_mail
from webapp.templating import output, render, serialize

__all__ = ['error']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.errors')

@output('error.html')
def error(request, response, exc_info):
    """Controller for displaying friendly error pages.
    
    :param request: the HTTP request
    :param response: the HTTP response
    :param exc_info: the exception type, value, and traceback as a tuple
    """
    try:
        return render('error/%s.html' % response.status_code, error=exc_info[1])
    except TemplateNotFound, e:
        return render(error=exc_info[1])

def error_filter(request, response, chain):
    debug_enabled = app.config.get('debug', '').lower() == 'true'
    try:
        try:
            retval = chain.next()(request, response, chain)
            if debug_enabled and 'debug' in request.GET:
                from webapp.debugging import debug
                return serialize(Stream(list(debug(request, response))))
            return retval

        except Exception, e:
            if isinstance(e, HTTPException) or \
                    'webapp.testing' in request.environ:
                raise
            exc_info = sys.exc_info()
            log.exception(e)
            try:
                if debug_enabled and 'webapp.debugging' not in request.environ:
                    try:
                        from webapp.debugging import debug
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
        response.status_code = e.code
        response.headers = response.headers.fromlist(e.headers)
        if e.code >= 400:
            return serialize(error(request, response, sys.exc_info()))
        else:
            return []

def _send_error_mail(exc_info, environ):
    from_address = app.config.get('error_email_from')
    to_addresses = [a.strip() for a in app.config.get('email_to', '').split(',')]
    if not from_address or not to_addresses:
        log.warn('"error_email_from" or "email_to" not configured, not sending '
                 'error mail')
        return

    request = app.ctxt.request
    host = request.headers.get('Host') or request.environ.get('SERVER_NAME')

    lines = []
    lines += [_('URL: %(url)s', url=construct_url(environ)), '', '']
    lines += [_('Traceback:'), '']
    exc_data = collector.collect_exception(*exc_info)
    traceback = formatter.format_text(exc_data)
    lines += traceback.splitlines()
    lines += ['', '']
    lines += [_('Environment:'), '']
    for key in sorted(environ.keys()):
        lines += ['%s = %r' % (key, environ[key])]
    text = '\n'.join(lines)

    try:
        send_mail(_('[%(host)s] %(type)s: %(value)s',
                    host=host, type=exc_info[0].__name__,
                    value=exc_info[1]), text, from_address, to_addresses)
    except Exception, e:
        log.exception(e)
