# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Utilities for autmated testing."""

from Cookie import BaseCookie as Cookie
from StringIO import StringIO

from diva import app
from diva.core import Application
from diva.util import decorator


def get_response_cookies(response):
    """Extract the cookie headers set in the ``Response`` object and return
    them as a `Cookie.BaseCookie` instance. If no cookie header are found in
    the response, return `None`.
    """
    buf = []
    for name, value in response.headerlist:
        if name.lower() == 'set-cookie':
            buf.append(value)
    if not buf:
        return None
    return Cookie('; '.join(buf))


def make_environ(server_protocol='HTTP/1.0', server_name='127.0.0.1',
                 server_port=None, method='GET', script_name='',
                 path_info='/', query_string='', remote_user=None,
                 url_scheme='http', host=None, body='', content_type=None,
                 headers=None):
    """Create a WSGI environment for testing purposes."""
    environ = {
        'wsgi.version': (1, 0),
        'wsgi.run_once': 0,
        'wsgi.multithread': 0,
        'wsgi.multiprocess': 0,
        'wsgi.url_scheme': url_scheme,
        'wsgi.input': StringIO(body),
        'wsgi.errors': StringIO(),
        'diva.testing': True,
        'SERVER_NAME': server_name,
        'SERVER_PROTOCOL': server_protocol,
        'SERVER_PORT': server_port or {'http': 80, 'https': 443}[url_scheme],
        'REQUEST_METHOD': method,
        'SCRIPT_NAME': script_name,
        'PATH_INFO': path_info,
        'QUERY_STRING': query_string,
        'CONTENT_LENGTH': len(body)
    }
    if remote_user is not None:
        environ['REMOTE_USER'] = remote_user
    if content_type is not None:
        environ['CONTENT_TYPE'] = content_type
    if headers is None:
        headers = {}
    if host is not None:
        headers['Host'] = host
    for name, value in headers.items():
        environ['HTTP_%s' % name.upper().replace('-', '_')] = value
    return environ


def with_app(cls=Application, **config):
    """Decorator for test functions that rely on a configured application,
    potentially based on a specific `Application` subclass.
    
    :param cls: the `Application` subclass to use
    :param config: any configuration options to set on the application
    :see: `with_environ` for a decorator to set up a request processing context
          for testing purposes
    """
    def decorate(func):
        @decorator(func)
        def wrapper(*args, **kwargs):
            app = cls(**config)
            try:
                func(*args, **kwargs)
            finally:
                Application._instance = None
        return wrapper
    return decorate


def with_environ(**kwargs):
    """Decorator for test functions that need a WSGI environment, for example
    for code that runs in the context of processing a request.
    
    This decorator can be combined with the `with_app` decorator to use a
    specific `Application` subclass, or an application with specific
    configuration. In this case, the `with_app` decorator needs to come before
    the `with_environ` decorator.
    
    :param kwargs: options for the WSGI environment, see the parameters of the
                   `make_environ` function.
    """
    environ_kwargs = kwargs
    def decorate(func):
        @decorator(func)
        def wrapper(*args, **kwargs):
            try:
                app.config
                testapp = app
            except AttributeError:
                testapp = Application()
            environ = make_environ(**environ_kwargs)
            app.prepare(environ)
            try:
                return func(*args, **kwargs)
            finally:
                app.cleanup(environ)
                Application._instance = None
        return wrapper
    return decorate
