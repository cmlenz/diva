# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""WSGI middleware that logs HTTP request and response headers."""

import logging

from webob import Request

__all__ = ['BasicAuthMiddleware', 'DigestAuthMiddleware']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.ext.wsgidump')


class DumpHeadersMiddleware(object):
    """A simple piece of WSGI middleware that logs request and response
    headers.
    """

    def __init__(self, application):
        self.application = application

    def __call__(self, environ, start_response):
        request = Request(environ)
        request_info = '\n'.join(
            ['Request: %s %r' % (request.method, request.path)] +
            [('\t' + name + ': ' + value) for name, value
             in request.headers.items()]
        )

        def _start_response(status, headers, exc_info=None):
            response_info = '\n'.join(
                ['Response: %s' % status] +
                [('\t' + name + ': ' + value) for name, value in headers]
            )
            log.info('%s\n%s', request_info, response_info)
            return start_response(status, headers, exc_info)

        return self.application(environ, _start_response)
